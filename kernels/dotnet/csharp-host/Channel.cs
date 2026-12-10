using System.Text;
using System.Text.Json.Nodes;
using Microsoft.Win32.SafeHandles;

namespace CSharpHost;

/// <summary>The kernel's two pipes: requests in, replies out, one JSON object per line.</summary>
sealed class Channel(StreamReader requests, StreamWriter replies)
{
    public static Channel FromEnvironment()
    {
        static FileStream Open(string variable, FileAccess access)
        {
            var fd = int.Parse(Environment.GetEnvironmentVariable(variable)
                               ?? throw new InvalidOperationException($"{variable} is not set: start me from the C# kernel."));
            Environment.SetEnvironmentVariable(variable, null); // not for the programs students run
            return new FileStream(new SafeFileHandle(fd, ownsHandle: true), access, bufferSize: 1);
        }
        var utf8 = new UTF8Encoding(false);
        return new Channel(
            new StreamReader(Open("JSS_REQUEST_FD", FileAccess.Read), utf8),
            new StreamWriter(Open("JSS_REPLY_FD", FileAccess.Write), utf8) { AutoFlush = true });
    }

    public JsonObject? Read() =>
        requests.ReadLine() is { } line ? JsonNode.Parse(line)?.AsObject() : null;

    public void Send(JsonObject message)
    {
        // The kernel shows a cell's output before acting on our reply.
        Console.Out.Flush();
        Console.Error.Flush();
        replies.WriteLine(message.ToJsonString());
    }

    /// <summary>Ask the notebook for a line of input; null when nobody can answer.</summary>
    public string? RequestInput(string prompt)
    {
        Send(new JsonObject { ["op"] = "input_request", ["prompt"] = prompt, ["password"] = false });
        return (string?)Read()?["value"];
    }
}

/// <summary>Console.In: Console.ReadLine() and friends ask the notebook.</summary>
sealed class NotebookInput(Channel channel) : TextReader
{
    string _line = "";
    int _position;
    bool _ended;

    bool Fill()
    {
        if (_position < _line.Length)
            return true;
        if (_ended)
            return false;
        var line = channel.RequestInput("");
        if (line is null)
        {
            _ended = true;
            return false;
        }
        (_line, _position) = (line + "\n", 0);
        return true;
    }

    public override int Peek() => Fill() ? _line[_position] : -1;

    public override int Read() => Fill() ? _line[_position++] : -1;

    public override string? ReadLine()
    {
        if (!Fill())
            return null;
        var rest = _line[_position..].TrimEnd('\n');
        _position = _line.Length;
        return rest;
    }
}
