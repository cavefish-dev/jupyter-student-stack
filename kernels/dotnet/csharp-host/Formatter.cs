using System.Collections;
using System.Globalization;
using System.Text;

namespace CSharpHost;

/// <summary>Shows the value of a cell's last expression, C# style:
/// "hi" → "hi" (quoted), [1, 2] → List&lt;int&gt;(2) { 1, 2 }.</summary>
static class Formatter
{
    const int MaxItems = 100;

    public static string Format(object? value) => value switch
    {
        null => "null",
        string s => Quote(s),
        char c => $"'{c}'",
        bool b => b ? "true" : "false",
        IFormattable f when value.GetType().IsPrimitive || value is decimal =>
            f.ToString(null, CultureInfo.InvariantCulture),
        IDictionary dictionary => Items(value, dictionary.Count,
            Entries(dictionary).Select(e => $"[{Format(e.Key)}] = {Format(e.Value)}")),
        IEnumerable sequence => Items(value, (sequence as ICollection)?.Count,
            sequence.Cast<object?>().Select(Format)),
        _ => value.ToString() ?? "",
    };

    static IEnumerable<DictionaryEntry> Entries(IDictionary dictionary)
    {
        var entries = dictionary.GetEnumerator(); // DictionaryEntry, unlike foreach on a Dictionary<,>
        while (entries.MoveNext())
            yield return entries.Entry;
    }

    static string Items(object value, int? count, IEnumerable<string> items)
    {
        var shown = items.Take(MaxItems + 1).ToList();
        var name = TypeName(value.GetType());
        if (value is Array)
            name = name.Insert(name.IndexOf('[') + 1, count.ToString()!);
        else if (count is not null)
            name += $"({count})";
        var body = string.Join(", ", shown.Take(MaxItems)) + (shown.Count > MaxItems ? ", ..." : "");
        return shown.Count == 0 ? $"{name} {{ }}" : $"{name} {{ {body} }}";
    }

    static string Quote(string s)
    {
        var builder = new StringBuilder("\"");
        foreach (var c in s)
            builder.Append(c switch
            {
                '"' => "\\\"",
                '\\' => "\\\\",
                '\n' => "\\n",
                '\r' => "\\r",
                '\t' => "\\t",
                _ => c.ToString(),
            });
        return builder.Append('"').ToString();
    }

    static readonly Dictionary<Type, string> Keywords = new()
    {
        [typeof(bool)] = "bool", [typeof(byte)] = "byte", [typeof(sbyte)] = "sbyte",
        [typeof(char)] = "char", [typeof(decimal)] = "decimal", [typeof(double)] = "double",
        [typeof(float)] = "float", [typeof(int)] = "int", [typeof(uint)] = "uint",
        [typeof(long)] = "long", [typeof(ulong)] = "ulong", [typeof(short)] = "short",
        [typeof(ushort)] = "ushort", [typeof(object)] = "object", [typeof(string)] = "string",
    };

    public static string TypeName(Type type)
    {
        if (Keywords.TryGetValue(type, out var keyword))
            return keyword;
        if (type.IsArray)
            return TypeName(type.GetElementType()!) + "[" + new string(',', type.GetArrayRank() - 1) + "]";
        if (Nullable.GetUnderlyingType(type) is { } underlying)
            return TypeName(underlying) + "?";
        var name = type.Name;
        if (name.StartsWith('<'))
            return "<anonymous>";
        if (!type.IsGenericType)
            return name;
        var tick = name.IndexOf('`');
        return (tick > 0 ? name[..tick] : name) + "<" + string.Join(", ", type.GetGenericArguments().Select(TypeName)) + ">";
    }
}
