"""Three utilities for Telegram private chats. Requires Python 3.10+."""
import json
import os
import re
import time
from contextlib import contextmanager
from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

NAME = "248"
USERNAME = "X248toolbot"
ABOUT = "Count words, do simple calculations, and convert everyday units in Telegram."
DESCRIPTION = (
    "248 gives you three tools inside Telegram. Count words and characters in your text, "
    "do quick arithmetic, or convert length, weight, and temperature. Tap Start and choose a tool."
)

TOOLS = {
    "Word Counter": "count",
    "Calculator": "calc",
    "Unit Converter": "convert",
}
COMMANDS = {
    "start": "Open the three tools",
    "count": "Count words and characters",
    "calc": "Do basic arithmetic",
    "convert": "Convert everyday units",
}
PROMPTS = {
    "count": "Send your text. I’ll count its words and characters.",
    "calc": "Send a calculation such as 245 * 3, 12.5 + 7, or 84 / 6. Use +, -, *, or /.",
    "convert": (
        "Send a conversion such as 10 km to mi, 5 kg to lb, or 25 C to F.\n\n"
        "Length: mm, cm, m, km, in, ft, yd, mi\n"
        "Weight: g, kg, oz, lb\n"
        "Temperature: C, F, K"
    ),
}
KEYBOARD = {"keyboard": [[{"text": label}] for label in TOOLS], "resize_keyboard": True}
NUMBER = r"[+-]?(?:\d{1,30}(?:\.\d{0,15})?|\.\d{1,15})"
ARITHMETIC = re.compile(rf"({NUMBER})\s*([+*/-])\s*({NUMBER})")
CONVERSION = re.compile(rf"({NUMBER})\s*([a-z°]+)\s+to\s+([a-z°]+)", re.IGNORECASE)
UNITS = (
    {"mm": "0.001", "cm": "0.01", "m": "1", "km": "1000", "in": "0.0254",
     "ft": "0.3048", "yd": "0.9144", "mi": "1609.344"},
    {"g": "0.001", "kg": "1", "oz": "0.028349523125", "lb": "0.45359237"},
)


def display(value):
    return format(value.normalize(), "f") if value else "0"


def count_words(value):
    # Treat contractions and hyphenated words as single words.
    words = re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", value)
    return (
        f"Words: {len(words):,}\n"
        f"Characters (including spaces): {len(value):,}\n"
        f"Characters (excluding whitespace): {sum(not c.isspace() for c in value):,}"
    )


def calculate(value):
    match = ARITHMETIC.fullmatch(value.strip().replace("×", "*").replace("÷", "/").replace("−", "-"))
    if match is None:
        return PROMPTS["calc"]
    left, operator, right = match.groups()
    operations = {"+": Decimal.__add__, "-": Decimal.__sub__, "*": Decimal.__mul__, "/": Decimal.__truediv__}
    try:
        with localcontext() as context:
            context.prec = 24
            result = operations[operator](Decimal(left), Decimal(right))
            return f"Result: {display(result)}"
    except (DivisionByZero, InvalidOperation):
        return "Division by zero is undefined. Try another calculation."


def convert_temperature(value, source, target):
    celsius = {"c": lambda: value, "f": lambda: (value - 32) * 5 / 9, "k": lambda: value - Decimal("273.15")}
    in_celsius = celsius[source]()
    if in_celsius < Decimal("-273.15"):
        raise ValueError("That temperature is below absolute zero.")
    return {"c": in_celsius, "f": in_celsius * 9 / 5 + 32, "k": in_celsius + Decimal("273.15")}[target]


def convert(value):
    match = CONVERSION.fullmatch(value.strip())
    if match is None:
        return PROMPTS["convert"]
    amount, source, target = match.groups()
    source, target = source.lower().lstrip("°"), target.lower().lstrip("°")
    number = Decimal(amount)
    with localcontext() as context:
        context.prec = 16
        for units in UNITS:
            if source in units and target in units:
                result = number if source == target else number * Decimal(units[source]) / Decimal(units[target])
                return f"{display(number)} {source} = {display(result)} {target}"
        if {source, target} <= {"c", "f", "k"}:
            try:
                result = convert_temperature(number, source, target)
            except ValueError as error:
                return str(error)
            if source == target:
                result = number
            return f"{display(number)} {source.upper()} = {display(result)} {target.upper()}"
    return "Choose two supported units from the same category.\n\n" + PROMPTS["convert"]


HANDLERS = {"count": count_words, "calc": calculate, "convert": convert}
WELCOME = "Welcome to 248. Choose Word Counter, Calculator, or Unit Converter below."


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        body = b"OK\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


@contextmanager
def health_server(port):
    if not port:
        yield
        return

    with ThreadingHTTPServer(("0.0.0.0", int(port)), HealthHandler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()


class TelegramError(Exception):
    def __init__(self, code, retry_after=None):
        super().__init__(f"Telegram API error {code}")
        self.code = code
        self.retry_after = retry_after


class Bot:
    def __init__(self, token):
        self.api_url = f"https://api.telegram.org/bot{token}/"
        self.active_tool = {}

    def call(self, method, **parameters):
        request = Request(
            self.api_url + method,
            data=json.dumps(parameters).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=45) as response:
                data = json.load(response)
        except HTTPError as error:
            with error:
                try:
                    data = json.load(error)
                except ValueError:
                    raise TelegramError(error.code) from None
        if not data.get("ok"):
            raise TelegramError(
                data.get("error_code"), data.get("parameters", {}).get("retry_after")
            )
        return data["result"]

    def setup(self):
        identity = self.call("getMe")
        if identity["username"].casefold() != USERNAME.casefold():
            raise SystemExit(f"This token belongs to a different Telegram bot. Use the token for @{USERNAME}.")
        if self.call("getWebhookInfo").get("url"):
            raise SystemExit("A webhook is currently configured. Disable it before using polling.")
        self.call("setMyName", name=NAME)
        self.call("setMyShortDescription", short_description=ABOUT)
        self.call("setMyDescription", description=DESCRIPTION)
        self.call("setMyCommands", commands=[
            {"command": command, "description": description}
            for command, description in COMMANDS.items()
        ])

    def reply(self, message):
        chat_id = message["chat"]["id"]
        text = message.get("text", "")
        if text.startswith("/"):
            parts = text.split(maxsplit=1)
            command, _, username = parts[0][1:].partition("@")
            if username and username.casefold() != USERNAME.casefold():
                return None
            if command == "start":
                self.active_tool.pop(chat_id, None)
                return WELCOME
            if command in HANDLERS:
                self.active_tool[chat_id] = command
                if len(parts) == 2:
                    return HANDLERS[command](parts[1])
                return PROMPTS[command]
            return "Choose a tool below or send /start to see the menu."
        if text in TOOLS:
            tool = TOOLS[text]
            self.active_tool[chat_id] = tool
            return PROMPTS[tool]
        if chat_id in self.active_tool:
            tool = self.active_tool[chat_id]
            return HANDLERS[tool](text) if text else PROMPTS[tool]
        return WELCOME

    def run(self):
        offset = 0
        while True:
            try:
                updates = self.call("getUpdates", offset=offset, timeout=25, allowed_updates=["message"])
                for update in updates:
                    message = update.get("message", {})
                    if message.get("chat", {}).get("type") == "private":
                        reply = self.reply(message)
                        if reply:
                            try:
                                self.call("sendMessage", chat_id=message["chat"]["id"], text=reply, reply_markup=KEYBOARD)
                            except TelegramError as error:
                                if error.code != 403:
                                    raise
                    offset = update["update_id"] + 1
            except TelegramError as error:
                if error.code in (401, 404):
                    raise SystemExit(f"{error}. Check the bot token.") from None
                if error.code == 409:
                    print("Telegram polling conflict. Retrying while the previous instance shuts down.", flush=True)
                else:
                    print(error, flush=True)
                time.sleep(error.retry_after or 5)
            except (URLError, TimeoutError):
                print("Telegram connection interrupted. Retrying.", flush=True)
                time.sleep(5)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Set TELEGRAM_BOT_TOKEN to the token from BotFather.")
    bot = Bot(token)
    try:
        bot.setup()
        # Render web services require an HTTP port. Workers run without one.
        with health_server(os.environ.get("PORT")):
            print(f"@{USERNAME} is polling for messages.", flush=True)
            bot.run()
    except (TelegramError, URLError, TimeoutError):
        raise SystemExit("Telegram setup failed. Check the token and connection, then restart.") from None
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
