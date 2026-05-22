import argparse
import json
import sys
import urllib.request
import urllib.error


def _ask_via_api(prompt: str) -> str:
    data = json.dumps({"prompt": prompt}).encode()
    req = urllib.request.Request(
        "http://localhost:8000/ask",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        resp = urllib.request.urlopen(req, timeout=180)
        return json.loads(resp.read())["response"]
    except urllib.error.HTTPError as e:
        detail = json.loads(e.read()).get("detail", str(e))
        raise RuntimeError(detail)


def cmd_ask(prompt: str):
    if not prompt:
        prompt = sys.stdin.read().strip()
    if not prompt:
        print("Error: no prompt provided", file=sys.stderr)
        sys.exit(1)
    try:
        result = _ask_via_api(prompt)
        print(result)
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: API not available ({e}). Is the container running?", file=sys.stderr)
        sys.exit(1)


def cmd_serve():
    import uvicorn
    from src.api import app
    from src.config import API_PORT
    uvicorn.run(app, host="0.0.0.0", port=API_PORT)


def cmd_login():
    from src.browser import AsyncBrowserManager
    from src.scraper import login

    async def _login():
        bm = AsyncBrowserManager()
        try:
            await bm.start()
            page = await bm.page()
            await login(page)
        finally:
            await bm.stop()

    import asyncio
    asyncio.run(_login())


def main():
    parser = argparse.ArgumentParser(description="gpto - ChatGPT CLI/API tool")
    sub = parser.add_subparsers(dest="command")

    ask = sub.add_parser("ask", help="Ask ChatGPT a question")
    ask.add_argument("prompt", nargs="?", help="Your prompt")
    ask.add_argument("-f", "--file", help="Read prompt from file")

    sub.add_parser("serve", help="Start the API server (default)")
    sub.add_parser("login", help="Open browser for manual login")

    args = parser.parse_args()

    if args.command == "ask":
        prompt = args.prompt
        if args.file:
            with open(args.file) as f:
                prompt = f.read()
        cmd_ask(prompt)
    elif args.command == "login":
        cmd_login()
    elif args.command == "serve" or args.command is None:
        cmd_serve()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
