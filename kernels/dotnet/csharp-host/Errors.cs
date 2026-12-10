using System.Diagnostics;
using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Scripting;

namespace CSharpHost;

/// <summary>Error replies with line numbers that point into the cell.</summary>
static class Errors
{
    public static JsonObject Compilation(CompilationErrorException e)
    {
        var lines = e.Diagnostics
            .Where(d => d.Severity == DiagnosticSeverity.Error)
            .Select(d =>
            {
                var position = d.Location.GetLineSpan().StartLinePosition;
                return $"line {position.Line + 1}, column {position.Character + 1}: {d.Id}: {d.GetMessage()}";
            })
            .ToList();
        return Reply("CompilationError", lines.FirstOrDefault() ?? e.Message, lines);
    }

    public static JsonObject Runtime(Exception exception)
    {
        if (exception is AggregateException { InnerExceptions.Count: 1 } aggregate)
            exception = aggregate.InnerExceptions[0];
        var lines = new List<string> { $"{exception.GetType().Name}: {exception.Message}" };
        lines.AddRange(CellFrames(exception));
        for (var inner = exception.InnerException; inner is not null; inner = inner.InnerException)
            lines.Add($" ---> {inner.GetType().Name}: {inner.Message}");
        return Reply(exception.GetType().Name, exception.Message, lines);
    }

    /// <summary>The stack frames in the students' code (cells are compiled as "Submission#N").</summary>
    static IEnumerable<string> CellFrames(Exception exception)
    {
        foreach (var frame in new StackTrace(exception, fNeedFileInfo: true).GetFrames())
        {
            var method = frame.GetMethod();
            var type = method?.DeclaringType;
            if (method is null || type?.FullName is not { } fullName || !fullName.StartsWith("Submission#"))
                continue;
            var where = Describe(type, method.Name);
            var line = frame.GetFileLineNumber();
            yield return line > 0 ? $"   at {where}, line {line}" : $"   at {where}";
        }
    }

    static string Describe(Type type, string method)
    {
        // Async methods and the cell's top-level code run in compiler-made state machines.
        if (type.Name.StartsWith("<<Initialize>>"))
            return "the cell";
        if (type.Name.StartsWith('<') && type.Name.IndexOf('>') is var end and > 1)
            return Describe(type.DeclaringType!, type.Name[1..end]);
        return type.Name.StartsWith("Submission#") ? method : $"{type.Name}.{method}";
    }

    static JsonObject Reply(string ename, string evalue, List<string> traceback) => new()
    {
        ["op"] = "done",
        ["status"] = "error",
        ["ename"] = ename,
        ["evalue"] = evalue,
        ["traceback"] = new JsonArray(traceback.Select(line => (JsonNode?)JsonValue.Create(line)).ToArray()),
    };
}
