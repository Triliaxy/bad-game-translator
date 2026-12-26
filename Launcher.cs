using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Launcher
{
    [STAThread]
    private static int Main(string[] args)
    {
        bool check = args.Length == 1 && args[0] == "--check";
        try
        {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string python = Path.Combine(root, ".venv", "Scripts", "pythonw.exe");
            string script = Path.Combine(root, "app.py");
            if (!File.Exists(python) || !File.Exists(script))
                throw new FileNotFoundException("Gardez le lanceur avec le projet et ouvrez Install.cmd.\nKeep the launcher in the project folder and open Install.cmd.");
            var start = new ProcessStartInfo(python,
                "-E -s -B -X utf8 \"" + script + "\"" + (check ? " --check" : ""));
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (var app = Process.Start(start))
            {
                app.WaitForExit();
                if (app.ExitCode != 0 && !check)
                    MessageBox.Show("Démarrage interrompu. / Startup failed.\nDiagnostic / Diagnostics\n.venv\\Scripts\\python.exe app.py",
                        "Bad Game Translator");
                return app.ExitCode;
            }
        }
        catch (Exception error)
        {
            if (!check) MessageBox.Show(error.Message, "Bad Game Translator");
            return 1;
        }
    }
}
