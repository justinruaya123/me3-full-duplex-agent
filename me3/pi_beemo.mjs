import {spawn} from "node:child_process";
import {once} from "node:events";
import {constants} from "node:fs";
import {access, open} from "node:fs/promises";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const checkout = fileURLToPath(new URL("../", import.meta.url));

export default function registerBeemo(pi, root = checkout) {
  pi.registerCommand("beemo", {
    description:"Open the graphical Beemo frontend",
    async handler(args, ctx) {
      if (args.trim()) {
        ctx.ui.notify("Use /beemo without arguments.", "warning");
        return;
      }

      const windows = process.platform === "win32";
      const executable = join(root, ".local", "bmod-target", "release",
        windows ? "bmod.exe" : "bmod");
      try {
        await access(executable, constants.X_OK);
      } catch {
        ctx.ui.notify(windows
          ? "The graphical launcher is missing. Run python beemo/setup.py first."
          : "The graphical launcher is missing. Run python3 start.py --setup-only first.", "error");
        return;
      }

      try {
        const log = await open(join(dirname(executable), "beemo-launch.log"), "a", 0o600);
        try {
          const child = spawn(executable, ["window"], {
            cwd:root, detached:true, stdio:["ignore", log.fd, log.fd], windowsHide:true,
          });
          await once(child, "spawn");
          child.unref();
          ctx.ui.notify("Opening the Beemo frontend…", "info");
        } finally {
          await log.close();
        }
      } catch {
        ctx.ui.notify("Could not start the Beemo frontend.", "error");
      }
    },
  });
}
