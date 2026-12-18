"""Run from the fork root using the Python bundled with Freefall for Windows."""
import asyncio
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "src" if (root / "src").is_dir() else root))
from freefall import cli
from freefall.config import load_config
from freefall.providers import chatgpt


async def check():
    config = load_config()
    for path in ("codex.exe", r"C:\Temp\codex.cmd", r"C:\Temp\codex.exe"):
        config.codex_bin = path
        if chatgpt.find_codex(config):
            raise RuntimeError("Unexpected CLI accepted")
    config.codex_bin = ""
    provider = chatgpt.create("default", config)
    if not provider.codex_bin or chatgpt.login_status(provider.codex_bin) != "chatgpt":
        raise RuntimeError("Signed Codex Desktop CLI with ChatGPT login required")
    try:
        await provider._client()
        print("Codex app-server OK")
    finally:
        await chatgpt.close_all()


def main():
    os.chdir(root)
    if "--serve" in sys.argv:
        return cli.main(["serve", "--host", "127.0.0.1", "--port", "18765",
                         "--provider", "chatgpt:default", "--decider", "structured:chatgpt:default",
                         "--only-named-hosted"])
    asyncio.run(check())
    if "--check" in sys.argv:
        return 0
    client = Path(sys.executable).parents[2] / "bin" / "freefall-windows.exe"
    if not client.is_file():
        raise FileNotFoundError(client)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 18765))
    with subprocess.Popen([sys.executable, "-I", "-B", __file__, "--serve"]) as brain:
        try:
            for _ in range(120):
                if brain.poll() is not None:
                    return 1
                try:
                    with socket.create_connection(("127.0.0.1", 18765), timeout=1):
                        break
                except OSError:
                    time.sleep(0.5)
            else:
                raise TimeoutError("Freefall startup")
            while brain.poll() is None:
                target = input("Application ouverte (notepad, chrome...) ou + pour ouvrir le Bloc-notes (Entree = quitter) > ").strip()
                if not target:
                    return 0
                if target == "+":
                    subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe")])
                    target = "notepad"
                    input("Verifie que le Bloc-notes affiche un document vide, puis appuie sur Entree. ")
                target = target.lower().removesuffix(".exe")
                if not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]*", target):
                    print("Indique le nom du processus sans chemin.")
                    continue
                print(f"Mode arriere-plan : Freefall peut lire et modifier les fenetres de {target}.")
                task = input("Instruction (Entree = quitter) > ").strip()
                if not task:
                    return 0
                subprocess.run([
                    str(client), "--brain", "ws://127.0.0.1:18765/v1/session",
                    "--mode", "background", "--private", target,
                    "--seconds", "300", "--text", task,
                ])
        finally:
            if brain.poll() is None:
                brain.terminate()


if __name__ == "__main__":
    sys.exit(main())
