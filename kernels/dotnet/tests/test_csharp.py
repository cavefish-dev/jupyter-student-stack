import threading
import time

KERNEL = "csharp"


def test_state_carries_over(kernel):
    r = kernel.run("int Square(int x) => x * x;\nvar n = 7;")
    assert r.status == "ok", r
    assert r.result is None
    r = kernel.run("Square(n)")
    assert r.result == "49", r


def test_console_output(kernel):
    r = kernel.run('Console.WriteLine("Hola, ñandú");\nConsole.Error.WriteLine("oops");')
    assert r.status == "ok", r
    assert r.stdout == "Hola, ñandú\n" and r.stderr == "oops\n"


def test_classes_and_linq(kernel):
    kernel.run("record Person(string Name, int Age);")
    r = kernel.run('var people = new List<Person> { new("Ada", 36), new("Alan", 41) };\n'
                   "people.Where(p => p.Age > 40).Select(p => p.Name).ToList()")
    assert r.result == 'List<string>(1) { "Alan" }', r


def test_result_formatting(kernel):
    assert kernel.run('"hi\\n"').result == '"hi\\n"'
    assert kernel.run("new[] { 1, 2, 3 }").result == "int[3] { 1, 2, 3 }"
    assert kernel.run("1.5").result == "1.5"
    assert kernel.run("true").result == "true"
    assert kernel.run("(string?)null").result == "null"
    assert kernel.run('new Dictionary<string, int> { ["a"] = 1 }').result == 'Dictionary<string, int>(1) { ["a"] = 1 }'


def test_compilation_error(kernel):
    r = kernel.run("var ok = 1;\nundefinedName + 1")
    assert r.status == "error", r
    assert r.error["ename"] == "CompilationError"
    assert r.error["traceback"][0].startswith("line 2, column 1: CS0103")


def test_runtime_error_keeps_earlier_definitions(kernel):
    r = kernel.run("var kept = 5;\nint Divide(int a, int b) => a / b;\n\nDivide(kept, 0)")
    assert r.status == "error", r
    assert r.error["ename"] == "DivideByZeroException"
    assert "   at Divide, line 2" in r.error["traceback"]
    assert "   at the cell, line 4" in r.error["traceback"]
    assert kernel.run("kept").result == "5"


def test_top_level_await(kernel):
    r = kernel.run("await Task.Delay(10);\n42")
    assert r.result == "42", r


def test_console_readline_asks_the_notebook(kernel):
    r = kernel.run('Console.Write("Name: ");\nvar name = Console.ReadLine();\n$"Hi {name}"',
                   allow_stdin=True, stdin_hook=lambda msg: kernel.client.input("Ada"))
    assert r.stdout == "Name: " and r.result == '"Hi Ada"', r


def test_console_readline_without_stdin_is_end_of_file(kernel):
    r = kernel.run("Console.ReadLine() is null", allow_stdin=False)
    assert r.result == "true", r


def test_interrupt_restarts_the_session(kernel):
    kernel.run("var before = 1;")
    timer = threading.Timer(3, kernel.km.interrupt_kernel)
    timer.start()
    started = time.time()
    r = kernel.run("while (true) { }")
    timer.join()
    assert time.time() - started < 30
    assert r.status == "error" and r.error["ename"] == "Interrupted", r
    r = kernel.run("before")
    assert r.status == "error" and r.error["ename"] == "CompilationError"


def test_failing_to_string_does_not_end_the_session(kernel):
    kernel.run("var survivor = 1;\nclass Broken { public override string ToString() => throw new InvalidOperationException(\"no\"); }")
    r = kernel.run("new Broken()")
    assert r.status == "error" and r.error["ename"] == "InvalidOperationException", r
    assert kernel.run("survivor").result == "1"
