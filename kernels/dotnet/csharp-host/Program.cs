// Host process for the C# kernel (protocol in ../dotnet_kernels/hostkernel.py).
// Every cell continues one Roslyn scripting session, so variables, methods and
// classes carry over between cells. Cell output goes to stdout/stderr; the
// kernel's requests and our replies travel over two extra pipes.

using System.Text;
using System.Text.Json.Nodes;
using CSharpHost;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Scripting;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Scripting;

var channel = Channel.FromEnvironment();
Console.SetIn(new NotebookInput(channel));
Console.OutputEncoding = new UTF8Encoding(false);

// The whole shared framework is available, as in a normal .NET project.
var frameworkDir = Path.GetDirectoryName(typeof(object).Assembly.Location)!;
var references = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
    .Split(Path.PathSeparator)
    .Where(path => Path.GetDirectoryName(path) == frameworkDir)
    .Select(path => MetadataReference.CreateFromFile(path));

var options = ScriptOptions.Default
    .WithReferences(references)
    .WithImports("System", "System.Collections.Generic", "System.IO", "System.Linq",
                 "System.Text", "System.Threading.Tasks")
    .WithEmitDebugInformation(true) // line numbers in runtime errors
    .WithFileEncoding(Encoding.UTF8);

// Compiling the first script loads Roslyn: do it now, not in the student's first cell.
ScriptState<object> state = await CSharpScript.RunAsync("", options);

while (channel.Read() is { } request)
{
    if ((string?)request["op"] != "execute")
        continue;
    var code = (string?)request["code"] ?? "";
    JsonObject reply;
    try
    {
        // catchException: keep what the cell defined before an exception stopped it.
        state = await state.ContinueWithAsync(code, options, catchException: _ => true);
        if (state.Exception is { } exception)
            reply = Errors.Runtime(exception);
        else
        {
            reply = new JsonObject { ["op"] = "done", ["status"] = "ok" };
            // A cell that ends in an expression (no semicolon) shows its value.
            if (HasValue(state.Script.GetCompilation()))
                reply["result"] = Formatter.Format(state.ReturnValue);
        }
    }
    catch (CompilationErrorException e)
    {
        reply = Errors.Compilation(e);
    }
    catch (Exception e) // e.g. the students' own ToString() throwing while we show a result
    {
        reply = Errors.Runtime(e);
    }
    channel.Send(reply);
}

// Does the cell end in an expression without a semicolon whose type is not void?
static bool HasValue(Compilation compilation)
{
    var tree = compilation.SyntaxTrees.Single();
    if (tree.GetRoot() is not CompilationUnitSyntax root
        || root.Members.LastOrDefault() is not GlobalStatementSyntax { Statement: ExpressionStatementSyntax statement }
        || !statement.SemicolonToken.IsMissing)
        return false;
    var type = compilation.GetSemanticModel(tree).GetTypeInfo(statement.Expression).Type;
    return type is not null && type.SpecialType != SpecialType.System_Void;
}
