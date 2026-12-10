# Host process for the PowerShell kernel (powershell.py, protocol in hostkernel.py).
# Every cell runs here, dot-sourced in this script's scope, so variables and
# functions carry over between cells. Cell output goes to stdout/stderr; the
# kernel's requests and our replies travel over two extra pipes.
# Host internals live in $__jss so they don't clash with the students' names.

$ProgressPreference = 'SilentlyContinue'   # progress bars garble notebook output
$PSStyle.OutputRendering = 'PlainText'     # no colour codes in saved notebooks

$__jss = @{ Width = 120 }
& {
    $utf8 = [Text.UTF8Encoding]::new($false)
    function Open-Pipe([string] $fd, [IO.FileAccess] $access) {
        $handle = [Microsoft.Win32.SafeHandles.SafeFileHandle]::new([IntPtr][int]$fd, $true)
        [IO.FileStream]::new($handle, $access, 1)
    }
    $__jss.Requests = [IO.StreamReader]::new((Open-Pipe $env:JSS_REQUEST_FD Read), $utf8)
    $__jss.Replies = [IO.StreamWriter]::new((Open-Pipe $env:JSS_REPLY_FD Write), $utf8)
    $__jss.Replies.AutoFlush = $true
}
Remove-Item Env:JSS_REQUEST_FD, Env:JSS_REPLY_FD   # not for the programs students run

$__jss.Send = {
    param($message)
    [Console]::Out.Flush()
    [Console]::Error.Flush()
    $__jss.Replies.WriteLine((ConvertTo-Json $message -Compress -Depth 4))
}

# One line per error: "Get-Item: Cannot find path '/nope' because it does not exist."
# plus the cell line when the error comes from the cell's own code.
$__jss.Describe = {
    param([Management.Automation.ErrorRecord] $record)
    $exception = $record.Exception
    if ($exception -is [Management.Automation.MethodInvocationException] -and
        $exception.InnerException -is [Management.Automation.ParseException]) {
        $exception = $exception.InnerException
    }
    if ($exception -is [Management.Automation.ParseException]) {
        return @($exception.Errors | ForEach-Object {
            "ParseError (line $($_.Extent.StartLineNumber)): $($_.Message)"
        })
    }
    $info = $record.InvocationInfo
    $name = if ($info -and $info.MyCommand) { $info.MyCommand.Name } else { $exception.GetType().Name }
    $where = if ($info -and -not $info.ScriptName -and $info.ScriptLineNumber -gt 0) {
        " (line $($info.ScriptLineNumber))"
    }
    "${name}${where}: $($exception.Message)"
}

$__jss.Complete = {
    param($request)
    $result = TabExpansion2 -inputScript $request.code -cursorColumn ([int]$request.cursor)
    & $__jss.Send @{
        op      = 'completions'
        matches = @($result.CompletionMatches | ForEach-Object CompletionText)
        start   = $result.ReplacementIndex
        end     = $result.ReplacementIndex + $result.ReplacementLength
    }
}

# Read-Host asks the notebook (the console is not connected to anything).
function Read-Host {
    [CmdletBinding()]
    param(
        [Parameter(Position = 0, ValueFromRemainingArguments)] $Prompt,
        [switch] $AsSecureString,
        [switch] $MaskInput
    )
    $text = if ($Prompt) { "$Prompt" + ': ' } else { '' }
    & $__jss.Send @{ op = 'input_request'; prompt = $text; password = [bool]($AsSecureString -or $MaskInput) }
    $reply = ConvertFrom-Json $__jss.Requests.ReadLine()
    if ($null -eq $reply.value) {
        throw 'Read-Host: nobody can answer, because this notebook is not running interactively.'
    }
    if ($AsSecureString) { ConvertTo-SecureString $reply.value -AsPlainText -Force } else { $reply.value }
}

# This loop runs at script scope on purpose: the cells are dot-sourced into it.
while ($null -ne ($__jss.Line = $__jss.Requests.ReadLine())) {
    $__jss.Request = ConvertFrom-Json $__jss.Line
    if ($__jss.Request.op -eq 'complete') {
        & $__jss.Complete $__jss.Request
        continue
    }
    $__jss.Failure = $null
    # do/while($false): a stray `break` or `continue` in a cell stops here, not the host.
    do {
        try {
            . ([scriptblock]::Create($__jss.Request.code)) 2>&1 |
                ForEach-Object {
                    if ($_ -is [Management.Automation.ErrorRecord]) {
                        [Console]::Out.Flush()
                        & $__jss.Describe $_ | ForEach-Object { [Console]::Error.WriteLine($_) }
                    } else {
                        $_
                    }
                } |
                Out-String -Stream -Width $__jss.Width |
                ForEach-Object { [Console]::Out.WriteLine($_) }
        } catch {
            $__jss.Failure = $_
        }
    } while ($false)

    if ($__jss.Failure) {
        $__jss.Exception = $__jss.Failure.Exception
        if ($__jss.Exception.InnerException -is [Management.Automation.ParseException]) {
            $__jss.Exception = $__jss.Exception.InnerException
        }
        & $__jss.Send @{
            op        = 'done'
            status    = 'error'
            ename     = $__jss.Exception.GetType().Name
            evalue    = $__jss.Exception.Message
            traceback = @(& $__jss.Describe $__jss.Failure)
        }
    } else {
        & $__jss.Send @{ op = 'done'; status = 'ok' }
    }
}
