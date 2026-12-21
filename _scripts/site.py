"""Update the site from a menu: python3 _scripts/site.py"""
import datetime, glob, json, os, re, readline, shutil, sys, termios, tty  # readline: arrow keys while typing

os.chdir(os.path.join(os.path.dirname(__file__), ".."))
THOUGHTS = "_data/thoughts.yml"
today = datetime.date.today().isoformat()
q = json.dumps  # a JSON string is a valid YAML string, quotes and all
BOLD, DIM, CYAN, GREEN, OFF = "\x1b[1m", "\x1b[2m", "\x1b[36m", "\x1b[32m", "\x1b[0m"


def key():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        return os.read(fd, 3)  # an arrow key is 3 bytes
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def pick(title, options):
    """↑↓ to move, Enter or → to choose, ← to go back, Esc to exit."""
    if not sys.stdin.isatty():  # piped input: read a number
        a = input()
        if not a.isdigit():
            raise EOFError
        return int(a) - 1
    width = shutil.get_terminal_size().columns - 6
    i = 0
    print(f"{BOLD}{title}{OFF} {DIM}↑↓ move · Enter choose · ← back · Esc exit{OFF}\x1b[?25l")
    try:
        while True:
            for n, o in enumerate(options):
                o = o[:width]
                print(f"\x1b[2K  {CYAN}❯ {o}{OFF}" if n == i else f"\x1b[2K    {DIM}{o}{OFF}")
            k = key()
            if k in (b"\x1b[A", b"k"):
                i = (i - 1) % len(options)
            elif k in (b"\x1b[B", b"j"):
                i = (i + 1) % len(options)
            elif k in (b"\r", b"\n", b"\x1b[C"):
                break
            elif k == b"\x1b[D":
                i = None
                break
            elif k in (b"\x1b", b"q", b"\x03", b"\x04"):
                raise KeyboardInterrupt
            print(f"\x1b[{len(options)}A", end="")
    finally:
        print(f"\x1b[{len(options) + 1}A\x1b[J\x1b[?25h", end="")  # fold the list into one line
    if i is None:
        raise EOFError
    print(f"{BOLD}{title}{OFF} {CYAN}{options[i]}{OFF}")
    return i


def ask(prompt, optional=False):
    a = input(f"{BOLD}{prompt}{OFF}{DIM}{' (optional)' if optional else ''}{OFF} › ").strip()
    if not a and not optional:
        raise EOFError
    return a


def write(prompt):
    """Several lines of Markdown (**bold**, - bullets). Two empty lines in a row finish."""
    print(f"{BOLD}{prompt}{OFF} {DIM}Markdown: **bold**, - bullets. Press Enter twice on an empty line to finish.{OFF}")
    lines = []
    while lines[-2:] != ["", ""]:
        try:
            lines.append(input(f"{DIM}│{OFF} ").rstrip())
        except EOFError:
            break
    text = "\n".join(lines).strip()
    if not text:
        raise EOFError
    return text


def done(msg):
    print(f"{GREEN}✓ {msg}{OFF}\n")


def thought():
    text = write("Thought")
    head, _, body = open(THOUGHTS).read().partition("\n")
    open(THOUGHTS, "w").write(f"{head}\n- date: {today}\n  text: {q(text)}\n{body}")
    done("Added.")


def reflect():
    lines = open(THOUGHTS).read().splitlines(keepends=True)
    starts = [i for i, l in enumerate(lines) if l.startswith("- ")]
    if not starts:
        return print("No thoughts yet.\n")
    texts = [json.loads(lines[i + 1].split("text: ", 1)[1]) for i in starts]
    n = pick("Reflect on", [t.splitlines()[0] for t in texts[:15]])  # ponytail: newest 15 only; add paging if you reply to older ones
    text = write("Reflection")
    end = starts[n + 1] if n + 1 < len(starts) else len(lines)
    new = f"    - date: {today}\n      text: {q(text)}\n"
    if "  replies:\n" not in lines[starts[n]:end]:
        new = "  replies:\n" + new
    lines.insert(end, new)
    open(THOUGHTS, "w").write("".join(lines))
    done("Added.")


def update(folder):
    files = sorted(glob.glob(f"{folder}/*.*"), reverse=True)
    titles = [re.search(r"^title: (.*)$", open(f).read(), re.M).group(1) for f in files]
    f = files[pick("Which one?", titles)]
    text = ask("Update")
    commit = ask("Link", optional=True)
    entry = f"  - date: {today}\n    text: {q(text)}\n" + (f"    commit: {commit}\n" if commit else "")
    lines = open(f).read().splitlines(keepends=True)
    end = lines.index("---\n", 1)  # closing line of the front matter
    if "updates:\n" in lines[:end]:
        lines.insert(lines.index("updates:\n") + 1, entry)
    else:
        lines.insert(end, "updates:\n" + entry)
    open(f, "w").write("".join(lines))
    done(f"Added to {f}")


actions = [("New thought", thought), ("Reflect on a thought", reflect),
           ("Update a passion project", lambda: update("_projects")),
           ("Update a portfolio item", lambda: update("_portfolio"))]
print(f"\n{BOLD}{CYAN}✦ tunglinn.github.io{OFF}\n")
while True:
    try:
        n = pick("What do you want to do?", [a[0] for a in actions] + ["Quit"])
        if n == len(actions):
            break
        actions[n][1]()
    except EOFError:  # ← or an empty answer: back to the menu, nothing written
        print(f"{DIM}Nothing written.{OFF}\n")
        if not sys.stdin.isatty():
            break
    except KeyboardInterrupt:  # Esc, q, Ctrl-C, Ctrl-D
        print(f"{DIM}Bye.{OFF}")
        break
