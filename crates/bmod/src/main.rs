use bmod::{Session, FRAME_BYTES};
use serde_json::{json, Value};
use std::io::{self, BufRead, Read, Write};
use std::{env, path::PathBuf, process::Command};

fn serve(input: impl BufRead, mut output: impl Write) -> io::Result<()> {
    let mut session = Session::default();
    let mut input = input;
    let mut record = Vec::new();
    loop {
        record.clear();
        let count = (&mut input)
            .take((FRAME_BYTES + 1) as u64)
            .read_until(b'\n', &mut record)?;
        if count == 0 {
            return Ok(());
        }
        if count > FRAME_BYTES || !record.ends_with(b"\n") {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid control frame length",
            ));
        }
        let reply = serde_json::from_slice::<Value>(&record)
            .map_err(|_| "invalid JSON")
            .and_then(|event| session.handle(event))
            .unwrap_or_else(|error| json!({"op":"error","message":error}));
        serde_json::to_writer(&mut output, &reply)?;
        output.write_all(b"\n")?;
        output.flush()?;
    }
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    if args.first().is_some_and(|v| v == "--stdio") {
        return serve(io::stdin().lock(), io::stdout().lock());
    }
    let root = std::path::absolute(
        env::var_os("ME3_CLIENT_HOME")
            .map(PathBuf::from)
            .unwrap_or(env::current_dir()?),
    )?;
    let script = root.join("integrations/me4/console.mjs");
    if !script.is_file() {
        return Err(io::Error::new(
            io::ErrorKind::NotFound,
            "run bmod from the project root or set ME3_CLIENT_HOME",
        ));
    }
    let installed = root.join(".local/windows-frontend/node_modules/node/bin/node.exe");
    let node = env::var_os("ME3_NODE").unwrap_or_else(|| {
        if installed.is_file() {
            installed.into_os_string()
        } else {
            "node".into()
        }
    });
    let status = Command::new(node)
        .arg(script)
        .args(args)
        .current_dir(&root)
        .env("ME3_CLIENT_HOME", &root)
        .env("BMOD_BIN", env::current_exe()?)
        .status()?;
    std::process::exit(status.code().unwrap_or(1))
}
