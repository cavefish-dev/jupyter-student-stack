# PowerShell profile for all users ($PSHOME/profile.ps1, installed by dotnet.sh).
#
# PowerShell's default colours assume a dark background: bright yellow commands,
# bright white numbers and yellow warnings can't be read on JupyterLab's light
# terminal. These mid-tone colours read well on light and dark backgrounds alike.
# The notebook kernel starts pwsh with -NoProfile, so this only affects terminals.

& {
    $e = [char]27
    $blue = "$e[38;5;33m"
    $green = "$e[38;5;28m"
    $teal = "$e[38;5;30m"
    $orange = "$e[38;5;166m"
    $purple = "$e[38;5;98m"
    $magenta = "$e[38;5;127m"
    $grey = "$e[38;5;244m"
    $default = "$e[39m"

    $f = $PSStyle.Formatting
    $f.FormatAccent = "$e[38;5;28;1m"
    $f.TableHeader = "$e[38;5;28;1m"
    $f.CustomTableHeaderLabel = "$e[38;5;28;1;3m"
    $f.ErrorAccent = "$e[38;5;30;1m"
    $f.Warning = $orange
    $f.Verbose = $grey
    $f.Debug = $purple
    $f.FeedbackName = $orange
    $f.FeedbackText = $teal
    $f.FeedbackAction = $default
    $PSStyle.Progress.Style = "$e[38;5;33;1m"

    $PSStyle.FileInfo.Directory = "$e[38;5;33;1m"
    $PSStyle.FileInfo.SymbolicLink = "$e[38;5;30;1m"
    $PSStyle.FileInfo.Executable = "$e[38;5;28;1m"
    foreach ($extension in @($PSStyle.FileInfo.Extension.Keys)) {
        if ($PSStyle.FileInfo.Extension[$extension] -match '\[(33|9[0-7])[;m]') {   # yellow / bright
            $PSStyle.FileInfo.Extension[$extension] = $orange
        }
    }

    # PSReadLine is only loaded in interactive sessions (terminals).
    if (Get-Module PSReadLine) {
        # The terminal tab shows this title instead of "Terminal N".
        $Host.UI.RawUI.WindowTitle = 'PowerShell'

        # Syntax colours while typing.
        Set-PSReadLineOption -Colors @{
            Default                = $default
            ContinuationPrompt     = $default
            Command                = $blue
            Parameter              = $grey
            Operator               = $grey
            String                 = $green
            Number                 = $purple
            Variable               = $orange
            Member                 = $teal
            Type                   = $teal
            Keyword                = $magenta
            Comment                = "$e[38;5;244;3m"
            Emphasis               = "$e[38;5;33;1m"
            Error                  = "$e[38;5;160m"
            Selection              = "$e[7m"
            InlinePrediction       = $grey
            ListPrediction         = $orange
            ListPredictionSelected = "$e[7m"
            ListPredictionTooltip  = "$e[38;5;244;3m"
        }
    }
}
