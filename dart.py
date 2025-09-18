import os
import json
import click
from rich.console import Console
from rich.prompt import Prompt
import requests
from datetime import datetime, timedelta

console = Console()

DART_DIR = os.path.expanduser("~/.dart")
CREDS_FILE = os.path.join(DART_DIR, "creds.json")


DART_LOGO = r"""
     ____             _   
    |  _ \  __ _ _ __| |_ 
    | | | |/ _` | '__| __|
    | |_| | (_| | |  | |_ 
    |____/ \__,_|_|   \__|
      AI CLI Assistant
"""

def ensure_dart_dir():
    if not os.path.exists(DART_DIR):
        os.makedirs(DART_DIR)

@click.group()
def cli():
    """Dart AI CLI 🤖"""
    pass

@cli.group(invoke_without_command=True)
@click.pass_context
def configure(ctx):
    """Manage Dart configuration"""
    if ctx.invoked_subcommand is None:
        # No subcommand -> run configure set
        ctx.invoke(configure_set)


@configure.command("set")
def configure_set():
    """Set AD username/password and GitLab token"""
    ensure_dart_dir()

    existing = {}
    if os.path.exists(CREDS_FILE):
        with open(CREDS_FILE, "r") as f:
            existing = json.load(f)

    username = Prompt.ask(
        "[bold cyan]Enter your AD username[/]",
        default=existing.get("username", "")
    )
    password = Prompt.ask(
        "[bold cyan]Enter your AD password[/]",
        password=True,
        default=mask_secret(existing.get("password", ""))
    )
    token = Prompt.ask(
        "[bold cyan]Enter your GitLab Personal Access Token[/]",
        password=True,
        default=mask_secret(existing.get("token", ""))
    )

    # Restore unmasked secrets if user just pressed Enter
    password = password if password != mask_secret(existing.get("password", "")) else existing.get("password", "")
    token = token if token != mask_secret(existing.get("token", "")) else existing.get("token", "")

    creds = {"username": username, "password": password, "token": token}
    with open(CREDS_FILE, "w") as f:
        json.dump(creds, f)

    console.print("[green]✅ Credentials updated in ~/.dart/creds.json[/]")


@configure.command("list")
@click.option("--show-secrets", is_flag=True, help="Show full password and token values")
def configure_list(show_secrets):
    """Show currently configured credentials"""
    if not os.path.exists(CREDS_FILE):
        console.print("[red]❌ No configuration found. Run 'dart configure set' first.[/]")
        return

    with open(CREDS_FILE, "r") as f:
        creds = json.load(f)

    console.print("[bold yellow]Current Dart configuration:[/]")
    console.print(f"  AD Username: {creds.get('username', '-')}")

    if show_secrets:
        console.print(f"  AD Password: {creds.get('password', '-')}")
        console.print(f"  GitLab Token: {creds.get('token', '-')}")
    else:
        console.print(f"  AD Password: {'*' * len(creds.get('password', '')) if creds.get('password') else '-'}")
        console.print(f"  GitLab Token: {creds.get('token')[:4]}****" if creds.get("token") else "-")


@cli.group()
def ai():
    """AI related commands"""
    pass

@ai.command()
def chat():
    try:
        """Start an interactive AI chat"""
        ensure_dart_dir()
        console.print(f"[bold magenta]{DART_LOGO}[/]")
        console.print("[yellow]Type 'exit' to quit the chat[/]\n")
        token = get_gitlab_token()
        history = []
        while True:
            user_input = Prompt.ask("[bold cyan]You[/]")
            if user_input.lower() in ["exit", "quit"]:
                console.print("[red]👋 Exiting chat...[/]")
                break

            # For now we just echo back (later we’ll connect to GitLab AI)
            bot_reply = send_gitlab_duo_chat(user_input)
            history.append({"role": "user", "content": user_input})
            history.append({"role": "assistant", "content": bot_reply})

            console.print(f"[bold green]Dart AI[/]: {bot_reply}")
    except click.Abort:
        return

def get_gitlab_token():
    """Load GitLab Personal Access Token from creds.json"""
    if not os.path.exists(CREDS_FILE):
        console.print("[red]❌ GitLab credentials not found. Run 'dart configure' first.[/]")
        raise click.Abort()

    with open(CREDS_FILE, "r") as f:
        creds = json.load(f)

    token = creds.get("token")
    if not token:
        console.print("[red]❌ GitLab token missing. Please set the token via 'dart configure'.[/]")
        raise click.Abort()

    return token

def mask_secret(secret: str) -> str:
    """Return masked version of a secret for display"""
    if not secret:
        return ""
    if len(secret) <= 4:
        return "*" * len(secret)
    return secret[:2] + "*" * (len(secret) - 4) + secret[-2:]

def send_gitlab_duo_chat(user_input, history=None):
    token = get_gitlab_token()
    url = "https://gitlab.com/api/v4/chat/completions"
    # If self-managed, the base URL might differ

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    body = {
        "content": user_input,
        # optionally include `additional_context` or history
    }
    # if you want context/history
    resp = requests.post(url, headers=headers, json=body)
    resp.raise_for_status()
    data = resp.json()
    # The shape of `data` depends on GitLab version / features
    # e.g., data["message"] or data["choices"][0]["message"]
    # Example parsing:
    reply = data.get("message") or (data.get("choices", [{}])[0].get("message", {}).get("content"))
    print(reply)
    return reply


if __name__ == "__main__":
    cli()
