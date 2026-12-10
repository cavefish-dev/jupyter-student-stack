import threading
import time

KERNEL = "powershell"


def test_output_and_state_carry_over(kernel):
    assert kernel.run("$x = 20; function Double($n) { $n * 2 }").status == "ok"
    r = kernel.run("Double ($x + 1)\nWrite-Host 'from host'")
    assert r.status == "ok", r
    assert r.stdout == "42\nfrom host\n"


def test_tables_are_formatted(kernel):
    r = kernel.run("[pscustomobject]@{ Name = 'Ada'; Age = 36 }, [pscustomobject]@{ Name = 'Alan'; Age = 41 }")
    assert r.status == "ok", r
    lines = [line.rstrip() for line in r.stdout.strip().splitlines()]
    assert lines[0].split() == ["Name", "Age"]
    assert lines[2].split() == ["Ada", "36"]


def test_non_terminating_error_goes_to_stderr(kernel):
    r = kernel.run("Get-Item /does/not/exist\n'still running'")
    assert r.status == "ok", r
    assert r.stderr.startswith("Get-Item (line 1): Cannot find path '/does/not/exist'")
    assert r.stdout == "still running\n"


def test_terminating_error_fails_the_cell(kernel):
    r = kernel.run("'before'\n\nthrow 'boom'")
    assert r.status == "error", r
    assert r.stdout == "before\n"
    assert r.error["evalue"] == "boom"
    assert "(line 3)" in r.error["traceback"][0]


def test_parse_error(kernel):
    r = kernel.run("if ($true) {\n 'x'")
    assert r.status == "error", r
    assert r.error["ename"] == "ParseException"
    assert r.error["traceback"][0].startswith("ParseError (line 1): Missing closing '}'")


def test_break_does_not_kill_the_session(kernel):
    kernel.run("$kept = 'yes'")
    assert kernel.run("break").status == "ok"
    assert kernel.run("$kept").stdout == "yes\n"


def test_exit_starts_a_new_session(kernel):
    kernel.run("$gone = 1")
    r = kernel.run("exit 3")
    assert r.status == "error" and r.error["ename"] == "SessionEnded", r
    assert "exit code 3" in r.error["evalue"]
    r = kernel.run("$null -eq $gone")
    assert r.stdout == "True\n"


def test_native_commands(kernel):
    r = kernel.run("echo hola | tr a-z A-Z")
    assert r.status == "ok", r
    assert r.stdout == "HOLA\n"


def test_unicode(kernel):
    assert kernel.run("'año ñandú €'").stdout == "año ñandú €\n"


def test_read_host_asks_the_notebook(kernel):
    prompts = []

    def answer(msg):
        prompts.append(msg["content"]["prompt"])
        kernel.client.input("Ada")

    r = kernel.run("$n = Read-Host 'Name'; \"Hi $n\"", allow_stdin=True, stdin_hook=answer)
    assert prompts == ["Name: "]
    assert r.stdout == "Hi Ada\n", r


def test_read_host_without_stdin_fails_clearly(kernel):
    r = kernel.run("Read-Host 'Name'", allow_stdin=False)
    assert r.status == "error"
    assert "not running interactively" in r.error["evalue"]


def test_completion(kernel):
    kernel.run("$myLongVariable = 1")
    reply = kernel.client.complete("Get-ChildIt", 11, reply=True, timeout=30)["content"]
    assert "Get-ChildItem" in reply["matches"]
    reply = kernel.client.complete("$myLong", 7, reply=True, timeout=30)["content"]
    assert "$myLongVariable" in reply["matches"]
    assert reply["cursor_start"] == 0 and reply["cursor_end"] == 7


def test_interrupt_restarts_the_session(kernel):
    kernel.run("$before = 1")
    timer = threading.Timer(3, kernel.km.interrupt_kernel)
    timer.start()
    started = time.time()
    r = kernel.run("Start-Sleep -Seconds 60")
    timer.join()
    assert time.time() - started < 30
    assert r.status == "error" and r.error["ename"] == "Interrupted", r
    assert kernel.run("$null -eq $before").stdout == "True\n"
