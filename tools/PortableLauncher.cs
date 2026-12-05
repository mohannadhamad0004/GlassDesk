using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

internal static class PortableLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
#if GLASSDESK11 || GLASSDESK30
        string script = Path.Combine(root, "src", "v11.py");
#elif GLASSDESK10
        string script = Path.Combine(root, "src", "v10.py");
#elif GLASSDESK09
        string script = Path.Combine(root, "src", "v09.py");
#else
        string script = Path.Combine(root, "src", "v08.py");
#endif
        if (!File.Exists(python) || !File.Exists(script))
        {
            MessageBox.Show("Extract the full GlassDesk archive before starting the app.",
                "GlassDesk", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 2;
        }

        var arguments = new StringBuilder("-B ");
        AppendArgument(arguments, script);
        foreach (string arg in args)
        {
            arguments.Append(' ');
            AppendArgument(arguments, arg);
        }

        try
        {
            var start = new ProcessStartInfo(python, arguments.ToString());
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            start.EnvironmentVariables.Remove("PYTHONPATH");
            start.EnvironmentVariables.Remove("PYTHONHOME");
            start.EnvironmentVariables.Remove("PYTHONSAFEPATH");
            start.EnvironmentVariables.Remove("TCL_LIBRARY");
            start.EnvironmentVariables.Remove("TK_LIBRARY");
            start.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
            using (var process = Process.Start(start))
            {
                process.WaitForExit();
                return process.ExitCode;
            }
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "GlassDesk", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    private static void AppendArgument(StringBuilder text, string argument)
    {
        text.Append('"');
        int slashes = 0;
        foreach (char value in argument)
        {
            if (value == '\\')
            {
                slashes++;
                continue;
            }
            if (value == '"')
            {
                text.Append('\\', slashes + 1);
            }
            text.Append('\\', slashes);
            slashes = 0;
            text.Append(value);
        }
        text.Append('\\', slashes * 2);
        text.Append('"');
    }
}
