using System;
using System.Diagnostics;
using System.IO;
using System.Security.Principal;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("GlassDesk")]
[assembly: System.Reflection.AssemblyProduct("GlassDesk")]

internal static class PortableLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        if (args.Length == 2 && args[0] == "--signin") {
            try { return SignIn(args[1]); }
            catch (Exception error) {
                Console.Error.WriteLine(error.Message);
                return 1;
            }
        }
        string python = Path.Combine(root, "runtime", "pythonw.exe");
#if GLASSDESK11 || GLASSDESK30 || GLASSDESK32 || GLASSDESK321 || GLASSDESK322 || GLASSDESK330 || GLASSDESK340 || GLASSDESK350 || GLASSDESK351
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
#if GLASSDESK351
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.5.1";
#elif GLASSDESK350
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.5.0";
#elif GLASSDESK340
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.4.0";
#elif GLASSDESK330
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.3.0";
#elif GLASSDESK322
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.2.2";
#elif GLASSDESK321
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.2.1";
#elif GLASSDESK32
            start.EnvironmentVariables["GLASSDESK_VERSION"] = "3.2";
#endif
            start.WorkingDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            start.EnvironmentVariables.Remove("PYTHONPATH");
            start.EnvironmentVariables.Remove("PYTHONHOME");
            start.EnvironmentVariables.Remove("PYTHONSAFEPATH");
            start.EnvironmentVariables.Remove("TCL_LIBRARY");
            start.EnvironmentVariables.Remove("TK_LIBRARY");
            start.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
            start.EnvironmentVariables["GLASSDESK_PARENT_PID"] = Process.GetCurrentProcess().Id.ToString();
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

    private static int SignIn(string mode)
    {
        if (mode != "read" && mode != "enable" && mode != "disable") return 1;
        string sid = WindowsIdentity.GetCurrent().User.Value;
        string name = "GlassDesk Sign-in " + sid;
        string exe = Application.ExecutablePath;
        dynamic scheduler = Activator.CreateInstance(Type.GetTypeFromProgID("Schedule.Service", true));
        scheduler.Connect();
        dynamic folder = scheduler.GetFolder(@"\");
        dynamic existing = null;
        try { existing = folder.GetTask(name); }
        // .NET can map HRESULT_FROM_WIN32(ERROR_FILE_NOT_FOUND) to either exception.
        catch (FileNotFoundException) { }
        catch (COMException error) {
            if (error.ErrorCode != unchecked((int)0x80070002)) throw;
        }
        if (mode == "enable") {
            dynamic task = scheduler.NewTask(0);
            task.Principal.UserId = sid;
            task.Principal.LogonType = 3; // TASK_LOGON_INTERACTIVE_TOKEN
            task.Principal.RunLevel = 0;
            task.Triggers.Create(9).UserId = sid; // TASK_TRIGGER_LOGON
            task.Settings.DisallowStartIfOnBatteries = false;
            task.Settings.StopIfGoingOnBatteries = false;
            task.Settings.ExecutionTimeLimit = "PT0S";
            dynamic action = task.Actions.Create(0);
            action.Path = exe;
            action.WorkingDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            existing = folder.RegisterTaskDefinition(name, task, 6, sid, null, 3, null);
        } else if (mode == "disable" && existing != null) {
            folder.DeleteTask(name, 0);
            existing = null;
        }
        if (mode != "read") {
            dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell", true));
            string startup = Environment.GetFolderPath(Environment.SpecialFolder.Startup);
            if (Directory.Exists(startup)) {
                foreach (string path in Directory.EnumerateFiles(startup, "*.lnk")) {
                    dynamic link = shell.CreateShortcut(path);
                    string target = Path.GetFileName((string)link.TargetPath);
                    string marker = (string)link.Description;
                    if (String.Equals(target, "GlassDesk.exe", StringComparison.OrdinalIgnoreCase) ||
                        (String.Equals(target, "pythonw.exe", StringComparison.OrdinalIgnoreCase) &&
                        (marker == "GlassDesk v0.8 startup launcher" || marker == "GlassDesk v0.9 startup launcher")))
                        File.Delete(path);
                }
            }
        }
        return existing != null && existing.Enabled &&
            String.Equals((string)existing.Definition.Actions.Item(1).Path, exe,
                          StringComparison.OrdinalIgnoreCase) ? 10 : 0;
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
