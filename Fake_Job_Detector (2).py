"""Fake Job Detection System | offline desktop project for Python 3.9+.

Run this file in Python IDLE with F5. No pip installs, accounts or API keys.
Run with --test to check the examples. Import analyze() for your own experiments.
The rules are educational heuristics. They do not verify any employer or URL.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


# 1. A small vocabulary of observable requests, with explanations in two languages.
@dataclass(frozen=True)
class Rule:
    key: str
    strong: bool
    title: str
    english: str
    hinglish: str
    pattern: str


REQUEST = r"(?:send|share|submit|give|provide|forward|upload|enter|tell|confirm|text|dm|whatsapp|reply with)"
CODE = r"(?:o[ .-]?t[ .-]?p|one[ -]time (?:password|code)|upi[ -]?pin|atm pin|cvv|password|verification code)"
ID = r"(?:aadh?aar(?: card)?|pan card|bank (?:account (?:details|number)|details|statement)|passport copy|card number)"
MONEY = r"(?:₹|rs\.?|inr|\$|rupees?)\s*\d[\d,]*|\d[\d,]*\s*(?:rupees?|rs\.?|rupay|rupaye|₹)"
FEE = (r"(?:registration|application|training|processing|verification|joining|placement|interview|"
       r"onboarding|recruitment|software|kit|exam|activation|membership|refundable|upfront|"
       r"offer letter|id card|laptop|courier|booking|service|documentation|security)"
       r"[ -]+(?:fees?|charges?|deposits?|payments?|amount|costs?)")
RULES = (
    Rule("secret", True, "Private code requested",
         "Never share an OTP, PIN, password or CVV with a recruiter.",
         "Recruiter ko OTP, PIN, password ya CVV kabhi mat bhejo.",
         rf"{REQUEST}\b.{{0,32}}?\b{CODE}|{CODE}\b.{{0,22}}?\b(?:bhej\w*|batao|dena|do|share karo|send karo|required|chahiye|mandatory)"),
    Rule("fee", True, "Upfront payment",
         "Do not pay a recruiter to secure a role. Check any official fee directly with the issuing organisation.",
         "Job pakki karne ke liye recruiter ko paise mat do. Official fee ho toh original notice se check karo.",
         rf"{FEE}|(?:advance|upfront|refundable|security|initial) (?:payment|deposit|amount|money)|"
         rf"(?:pay|transfer|deposit|recharge|send|submit|invest|paying)\s+(?:(?:just|only|a|the|us|me|now|of)\s+){{0,3}}"
         rf"(?:{MONEY}|(?:small )?(?:fee|fees|deposit|money|charges|amount|advance)|[1-9]\d{{1,7}})|"
         rf"(?:{MONEY}|\d+|paise|fees?|payment)\s+(?:(?:abhi|pehle|jama|pay|transfer|send|deposit|submit) )?"
         r"(?:bhej\w*|kar do|karo|kro|karna|karni|kijiye|bharo|den[ai]|do|lageg[ai])|"
         r"(?:recharge|top[ -]?up) (?:your |the )?(?:wallet|account)|"
         r"(?:pay|deposit|recharge).{0,25}?\b(?:to (?:unlock|withdraw|release|join|register)|before (?:joining|interview))|"
         rf"(?:fee[s]?|deposit|payment|charges?)\s*(?:of|is|:|=|-)?\s*(?:{MONEY}|[1-9]\d+)"),
    Rule("tasks", True, "Paid likes or reviews",
         "Tasks that pay for likes or ratings can lead to demands for deposits. Do not top up an account.",
         "Likes aur ratings ke badle paise ka vaada karke deposit maang sakte hain. Account recharge mat karo.",
         r"(?:like|liking|rate|rating|review|reviewing)\s+(?:\d+ |our |these |youtube |instagram |google )*"
         r"(?:videos?|reels?|posts?|products?|hotels?|restaurants?|apps?)\b.{0,40}?\b(?:earn|paid|money|rupees|kama\w*|pao)|"
         r"(?:earn|paid|money|commission|kamao)\b.{0,45}?\b(?:likes?|liking|rating|rate|reviews?|reviewing)\s+"
         r"(?:videos?|products?|posts?|reels?|hotels?|apps?|on google|youtube|instagram)|"
         r"(?:videos?|reels?|posts?) (?:ko )?like k(?:a)?ro.{0,32}?(?:kama\w*|pao|milenge|earn)|"
         r"(?:paid|earn|pay|payment).{0,20}?\b(?:per (?:like|rating)|for (?:likes|positive reviews))"),
    Rule("documents", False, "Identity or bank details",
         "Confirm who is collecting these details and why, especially before an interview.",
         "Interview se pehle ID ya bank details maang rahe hain toh pehle company aur reason verify karo.",
         rf"{REQUEST}\b.{{0,34}}?\b{ID}|{ID}\b.{{0,20}}?\b(?:bhej\w*|do|dena|share karo|required|chahiye|mandatory)"),
    Rule("selection", False, "Selection without screening",
         "Ask for the role, interview process and written offer through an official company contact.",
         "Company ke official contact se role, interview process aur offer confirm karo.",
         r"(?:guaranteed|confirmed|direct|instant|100\s*%|sure)[ -]+(?:job|placement|selection|hiring|joining)|"
         r"(?:job|selection|placement) (?:is )?(?:guaranteed|guarantee|pakki|pakka|confirm(?:ed)?)|"
         r"(?:no|without)(?: any| an?)? (?:interviews?|screening|tests?)\b(?! (?:fee|charge|deposit|payment|cost|details|date))|"
         r"bina interview|interview (?:nahi|nhi|nahin) (?:hoga|dena|chahiye)"),
    Rule("pressure", False, "Pressure to act",
         "Pause and check the deadline independently before responding.",
         "Jaldi mein reply ya payment mat karo. Deadline alag se check karo.",
         r"(?:pay|reply|respond|confirm|act|join|transfer|send money) (?:right now|immediately|now|within \d+ (?:minutes?|mins?|hours?))|"
         r"offer expires (?:today|in \d+ (?:minutes?|mins?|hours?))|last chance|only \d+ (?:seats?|slots?) left|"
         r"(?:turant|abhi) (?:reply|payment|pay|confirm|paise)|sirf aaj"),
    Rule("chat", False, "Chat is the only contact",
         "Messaging alone proves little. Check the vacancy on the employer’s own careers page.",
         "Sirf chat par bharosa mat karo. Company ke careers page par vacancy check karo.",
         r"(?:whats\s?app|telegram|text|chat|dm) (?:messages? )?only|only (?:on |via |through |by )?(?:whats\s?app|telegram|text|chat|dm)|"
         r"sirf (?:whats\s?app|telegram)|(?:whats\s?app|telegram) (?:par|pe) hi"),
    Rule("email", False, "Personal email address",
         "A personal mailbox can be legitimate. Confirm the sender through a separate company channel.",
         "Personal email genuine bhi ho sakti hai. Company se sender ka naam alag se confirm karo.",
         r"@(?:gmail|yahoo|outlook|hotmail|protonmail|rediffmail)\.(?:com|in|co\.in)"),
    Rule("earnings", False, "Easy income promise",
         "Ask for the duties, hours and payment terms in writing. Check who is paying.",
         "Kaam, hours aur payment ki terms likhit mein maango. Pata karo payment kaun karega.",
         r"(?:guaranteed|unlimited|instant|effortless|easy|assured) (?:daily |weekly |monthly )?(?:income|earnings|money|cash|returns)|"
         r"(?:earn|income|money|salary|paid)\b.{0,40}?\b(?:no work|zero effort|without (?:any )?(?:work|effort)|in \d+ minutes?)|"
         r"bina (?:kaam|mehnat) (?:ke )?(?:paise|kama\w*)"),
)

# A match never adds more than one finding per category. The boundary also
# allows the rupee sign and @ to start a match immediately after a word.
PATTERNS = [(rule, re.compile(r"(?:(?<!\w)|(?=[@₹$]))(?:" + rule.pattern + r")(?!\w)", re.I))
            for rule in RULES]
NEGATIVE = re.compile(
    r"\b(?:no|not|never|without|don['’]?t|won['’]?t|doesn['’]?t|didn['’]?t|"
    r"avoid|beware of|refuse to|mat|nahi|nahin|nhi|zero|free of)\b(?:\s+[\w'’-]+){0,9}\s*$", re.I)
DISCLAIMED = re.compile(
    r"^\s*[:=-]?\s*(?:(?:is|are|will be|ki|ka|deni|dena|lagti|kisi ko|share|bhejna|pay)\s+){0,3}"
    r"(?:never|not|waived|free|nil|none|nahi|nahin|nhi|mat|zero)\b|"
    r"^\s*(?:is|:|=|-|of)?\s*(?:rs\.?|₹|inr|\$)?\s*0+(?:\.0+)?(?![\d.,]\d|\d)", re.I)


@dataclass(frozen=True)
class Finding:
    rule: Rule
    start: int
    end: int


@dataclass(frozen=True)
class Result:
    label: str
    findings: tuple
    advice: tuple


def is_disclaimer(key, line, match):
    """Use nearby words to avoid turning common safety notices into alerts."""
    if key in ("email", "chat", "pressure"):
        return False
    before = line[max(0, match.start() - 65):match.start()]
    before = re.split(r"[,;:!?]|\b(?:but|however|yet|lekin|magar|instead|then)\b", before, flags=re.I)[-1]
    after = line[match.end():match.end() + 52]
    if DISCLAIMED.match(after) or re.search(r"\b(?:mat|nahi|nahin|nhi|never|not)\b", match.group(), re.I):
        return True
    # "No interview, pay a fee" and "No experience required" are separate claims.
    before = re.split(r"\b(?:interview|experience|qualification|degree|skills|investment|exam|test|needed|required|necessary)\b", before, flags=re.I)[-1]
    if NEGATIVE.search(before.rstrip() + " "):
        return True
    if key == "fee":
        amounts = re.findall(r"\d+", match.group())
        if amounts and not any(a.strip("0") for a in amounts):
            return True
        if re.search(r"\b(?:we|employer|company|you will receive|salary|stipend|gross|base|monthly|annual|hourly|fixed|starting|daily|per month|take home|basic)\s+(?:will\s+)?$", before, re.I):
            return True
        if re.match(r"pay\s+(?:₹|rs|inr|\$|\d)", match.group(), re.I) and re.match(r"\s*(?:per (?:month|hour|day|annum|week)|monthly|daily|weekly|hourly|/\s*(?:mo|month|day|hr|hour))\b", after, re.I):
            return True
    return False


def analyze(text):
    """Return a qualitative review with character offsets into the original text."""
    findings = {}
    # Preserve source offsets even when a message contains spaces used for styling.
    raw = re.sub(r"[\t\u00a0\u200b*_•|]", " ", text)
    raw = re.sub(r"[—–‑]", "-", raw)
    positions = [i for i, c in enumerate(raw) if c != " " or i == 0 or raw[i-1] != " "]
    clean = "".join(raw[i] for i in positions)
    for line in re.finditer(r"[^!?\n;।]+", clean):
        # Do not split abbreviations like Rs. or email addresses.
        for piece in re.finditer(r".+?(?:(?<!\bRs)\.(?=\s|$)|$)", line.group(), re.I):
            part = piece.group()
            base = line.start() + piece.start()
            for rule, pattern in PATTERNS:
                if rule.key in findings:
                    continue
                for match in pattern.finditer(part):
                    if not is_disclaimer(rule.key, part, match):
                        start = positions[base + match.start()]
                        end = positions[base + match.end() - 1] + 1
                        findings[rule.key] = Finding(rule, start, end)
                        break
    hits = tuple(findings[r.key] for r in RULES if r.key in findings)
    if any(f.rule.strong for f in hits):
        return Result("High risk", hits, (
            "Pause before responding. Confirm the offer through an independent company contact.",
            "Reply karne se pehle ruko. Company ke official contact se offer alag se verify karo."))
    if hits:
        return Result("Review needed", hits, (
            "These details need a second look. They can also appear in genuine job posts.",
            "In baaton ko dobara check karo. Ye genuine job posts mein bhi ho sakti hain."))
    if len(re.findall(r"\w+", re.sub(r"https?://\S+", "", text))) < 8:
        return Result("Too little text", (), (
            "Paste the full message, including the application steps and any requests for money.",
            "Poora message paste karo. Apply karne ke steps aur payment wali lines bhi daalo."))
    return Result("No flags found", (), (
        "The rules found no matching phrases. Confirm the opening on the employer’s careers page.",
        "Koi rule match nahi hua. Company ke careers page par vacancy phir bhi verify karo."))


# 2. Fictional examples and optional local file operations.
SAMPLES = {
    "Joining fee": (
        "DATA ANALYST INTERN   /   Mohali\n\n"
        "Your profile has been selected for a remote internship. "
        "Stipend: ₹18,000 per month.\n\n"
        "No interview required. Pay a refundable registration fee of ₹999 to reserve your seat.\n\n"
        "Our team will send the offer letter after payment. Contact us on WhatsApp only."),
    "Hinglish offer": (
        "Part-time work from home\n\nVideos like karo aur roz ₹3,000 kamao. "
        "Pehle ₹500 jama karo. Payment verify karne ke liye apna OTP bhejo.\n\n"
        "Sirf Telegram par baat hogi. Abhi reply karo!"),
    "Check the contact": (
        "Operations intern, Chandigarh\n\nPrepare weekly reports and track inventory. "
        "The stipend is ₹12,000 per month. An interview is required.\n\n"
        "Apply via Telegram only. Please reply within 15 minutes."),
    "No fees": (
        "Junior reporting analyst • Chandigarh\n\n"
        "Prepare weekly dashboards and check sales records. Work with the reporting team "
        "on monthly reviews.\n\nApply on our careers page. Shortlisted applicants complete "
        "a skills test and a video interview.\n\nNo registration fee is required. Never share your OTP."),
}
LIMIT = 40_000
NOTICE = "Only the wording was checked. A missed warning is possible. The employer has not been verified."
SOURCES = (
    "I4C · Fake job advisory", "https://cybercrime.gov.in/Webform/theme/resources/advisories/ADVISORY%20TAU-ADV-004_Captcha%20Filling%20Fraud_08.04.2025.pdf",
    "RBI · Digital fraud prevention", "https://rbi.org.in/commonman/Upload/english/Content/PDFs/English%20BEAWARE.pdf",
    "FTC · Recruiter impersonation", "https://consumer.ftc.gov/consumer-alerts/2023/12/how-spot-latest-job-scams",
    "FTC · Task scams", "https://consumer.ftc.gov/consumer-alerts/2024/11/task-scams-create-illusion-making-money",
)


def make_report(result, hindi):
    """Omit the original message, email addresses and other personal details."""
    lines = ["JOBCHECK  /  Fake Job Detection System", "", result.label,
             result.advice[hindi], "", f"Findings: {len(result.findings)}"]
    for hit in result.findings:
        rule = hit.rule
        lines += ["", rule.title, rule.hinglish if hindi else rule.english]
    return "\n".join(lines + ["", NOTICE, "", "Reference material", *SOURCES]) + "\n"


def scan_csv(path):
    """Keep row numbers so the output can be joined to the input without copying private text."""
    if path.stat().st_size > 3_000_000:
        raise ValueError("Please split your CSV into files of up to 3 MB each.")
    results = [["record", "assessment", "flag_count", "strong_flags", "review_flags"]]
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = [s.strip().casefold().replace(" ", "_") for s in next(reader, [])]
        columns = ("description", "job_description", "job_post", "message", "text")
        col = next((header.index(s) for s in columns if s in header), None)
        if col is None:
            raise ValueError("Add a column named description to the first row of the CSV.")
        for n, row in enumerate(reader, 1):
            if n > 5000:
                raise ValueError("Please split your CSV into groups of up to 5,000 records.")
            text = row[col].strip() if len(row) > col else ""
            if len(text) > LIMIT:
                raise ValueError(f"Record {n} exceeds {LIMIT:,} characters.")
            result = analyze(text)
            strong = [hit.rule.title for hit in result.findings if hit.rule.strong]
            review = [hit.rule.title for hit in result.findings if not hit.rule.strong]
            results.append([n, result.label, len(result.findings), " | ".join(strong), " | ".join(review)])
    if len(results) == 1:
        raise ValueError("There are no job descriptions below the header.")
    return results


# 3. Desktop interface. The input and analysis never leave this program.
NAVY, INK, MUTED = "#10263B", "#152E43", "#52697C"
PAPER, WHITE, EDGE = "#F0F4F7", "#FFFFFF", "#D7E2E9"
TEAL, MINT = "#006B61", "#75E5C3"
RED, ROSE, AMBER, SAND = "#AB302F", "#FFE4E0", "#875009", "#FFF0C8"
FONT = "Segoe UI" if sys.platform == "win32" else "Helvetica"


def font(size, bold=False):
    return FONT, -size, "bold" if bold else "normal"


def label(parent, text, size=14, color=INK, bold=False, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, font=font(size, bold),
                    anchor="w", justify="left", bd=0, padx=0, pady=0, **kw)


def button(parent, text, command, bg=PAPER, fg=TEAL, size=14):
    b = tk.Button(parent, text=text, command=command, font=font(size, True), cursor="hand2",
                  bg=bg, fg=fg, bd=0, relief="flat", highlightthickness=0, padx=13, pady=7,
                  activebackground="#C7F2E6", activeforeground=NAVY, disabledforeground="#8096A2")
    b.bind("<Enter>", lambda e: b.config(bg="#DAF2EF", fg=NAVY) if b["state"] == "normal" else None)
    b.bind("<Leave>", lambda e: b.config(bg=bg, fg=fg))
    return b


def panel(parent, bg=WHITE, **kw):
    return tk.Frame(parent, bg=bg, **kw)


def text_area(parent, background=WHITE, **kw):
    frame = panel(parent, background)
    frame.pack(fill="both", expand=True)
    box = tk.Text(frame, width=1, height=1, wrap="word", padx=14, pady=12, relief="flat",
                  highlightthickness=0, bg=background, fg=INK, font=font(16),
                  selectbackground="#BBDCF9", selectforeground=NAVY, spacing3=4, **kw)
    bar = ttk.Scrollbar(frame, command=box.yview)
    bar.pack(side="right", fill="y")
    box.configure(yscrollcommand=bar.set)
    box.pack(side="left", fill="both", expand=True)
    return box


class JobCheck:
    def __init__(self, root):
        self.root = root
        root.title("JobCheck  |  Fake Job Detection System")
        root.configure(bg=PAPER)
        root.geometry(f"{min(1100, root.winfo_screenwidth()-40)}x{min(720, root.winfo_screenheight()-88)}")
        root.minsize(790, 540)
        self.result = None
        self.hindi = tk.BooleanVar(value=True)
        self.sample = tk.StringVar(value="Joining fee")

        top = panel(root, NAVY, padx=24, pady=14)
        top.pack(fill="x")
        logo = tk.Canvas(top, width=35, height=38, bg=NAVY, highlightthickness=0)
        logo.pack(side="left", padx=(0, 10))
        logo.create_polygon(17,1, 33,7, 31,24, 25,31, 17,37, 9,31, 3,24, 1,7, fill=MINT)
        logo.create_line(9,18, 15,24, 25,12, fill=NAVY, width=3, capstyle="round", joinstyle="round")
        label(top, "JobCheck", 24, WHITE, True).pack(side="left")
        label(top, "  /  Fake Job Detection System", 15, "#C2D5E2").pack(side="left")
        button(top, "How it works", self.help, "#243F55", WHITE).pack(side="right")
        label(top, "●   Offline", 13, MINT, True).pack(side="right", padx=18)

        toolbar = panel(root, PAPER)
        toolbar.pack(fill="x", padx=24, pady=16)
        button(toolbar, "+  New check", self.clear, NAVY, WHITE).pack(side="left")
        label(toolbar, "Try a sample", 14, MUTED).pack(side="left", padx=(20, 8))
        choices = ttk.Combobox(toolbar, textvariable=self.sample, values=list(SAMPLES),
                               font=font(14), width=18, state="readonly")
        choices.pack(side="left", ipady=4)
        choices.bind("<<ComboboxSelected>>", self.load_sample)
        button(toolbar, "Scan CSV", self.batch, WHITE).pack(side="right")
        tk.Checkbutton(toolbar, text="Hinglish tips", variable=self.hindi, command=self.render,
                       font=font(14, True), bg=PAPER, fg=TEAL, activebackground=PAPER,
                       cursor="hand2", highlightthickness=0).pack(side="right", padx=12)

        bottom = panel(root, PAPER)
        bottom.pack(side="bottom", fill="x", padx=24, pady=12)
        label(bottom, "Text checks only   •   Always verify the employer independently.", 13, MUTED).pack(side="left")
        label(bottom, "Ctrl + Enter   /   Check post", 13, MUTED, True).pack(side="right")

        body = panel(root, PAPER)
        body.pack(fill="both", expand=True, padx=24)
        body.columnconfigure((0, 1), weight=1, uniform="cards")
        body.rowconfigure(0, weight=1)
        left, right = [panel(body, padx=18, pady=16, highlightthickness=1,
                             highlightbackground=EDGE) for _ in range(2)]
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        head = panel(left)
        head.pack(fill="x")
        label(head, "Job description", 20, INK, True).pack(side="left")
        button(head, "Open .txt", self.open_file).pack(side="right")
        self.status = label(left, "", 13, MUTED)
        self.status.pack(fill="x", pady=(6, 12))
        action = panel(left)
        action.pack(side="bottom", fill="x", pady=(14, 0))
        button(action, "Check job post", self.scan, TEAL, WHITE, 16).pack(fill="x", ipady=3)
        border = panel(left, "#FBFCFD", highlightthickness=1, highlightbackground=EDGE)
        border.pack(fill="both", expand=True)
        self.input = text_area(border, "#FBFCFD", insertbackground=TEAL, undo=True)
        self.input.tag_configure("strong", background=ROSE, foreground=RED)
        self.input.tag_configure("review", background=SAND, foreground=AMBER)
        self.input.bind("<<Modified>>", self.edited)
        self.input.bind("<Control-a>", self.select_all)
        self.input.bind("<Control-Return>", self.scan)
        root.bind("<Control-Return>", self.scan)

        head = panel(right)
        head.pack(fill="x")
        label(head, "Assessment", 20, INK, True).pack(side="left")
        self.save = button(head, "Save report", self.export)
        self.save.pack(side="right")
        self.banner = panel(right, PAPER, padx=14, pady=12)
        self.banner.pack(fill="x", pady=(13, 8))
        self.count = label(self.banner, "", 13, MUTED, True)
        self.count.pack(side="right", anchor="n", pady=(5, 0))
        self.verdict = label(self.banner, "", 22, INK, True)
        self.verdict.pack(fill="x")
        self.guidance = label(right, "", 15, MUTED, wraplength=300)
        self.guidance.pack(fill="x", pady=(0, 10))
        self.guidance.bind("<Configure>", lambda e: self.guidance.config(wraplength=max(200, e.width-5)))
        panel(right, EDGE, height=1).pack(fill="x")
        self.details = text_area(right, cursor="arrow")
        self.details.configure(padx=1, pady=2, font=font(15), fg=MUTED)
        for tag, color in (("strong", RED), ("review", AMBER), ("neutral", TEAL)):
            self.details.tag_configure(tag, foreground=color, font=font(13, True), spacing1=12)
        self.details.tag_configure("heading", font=font(17, True), foreground=INK, spacing1=2)
        self.details.tag_configure("tip", font=font(15), foreground=MUTED, spacing3=6)
        self.details.tag_configure("quote", font=font(14), foreground=TEAL, underline=True)
        self.replace(SAMPLES[self.sample.get()], demo=True)

    def select_all(self, event):
        self.input.tag_add("sel", "1.0", "end-1c")
        return "break"

    def content(self):
        return self.input.get("1.0", "end-1c")

    def replace(self, text, demo=False):
        if not demo:
            self.sample.set("")
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.input.edit_reset()
        self.input.edit_modified(False)
        self.input.yview_moveto(0)
        self.scan()

    def clear(self):
        self.replace("")
        self.input.focus_set()

    def load_sample(self, event):
        choice = self.sample.get()
        current = self.content()
        if current.strip() and current not in SAMPLES.values():
            if not messagebox.askyesno("Load example", "Replace the current text with a fictional sample?"):
                self.sample.set("")
                return
        self.replace(SAMPLES[choice], demo=True)

    def edited(self, event):
        if self.input.edit_modified():
            self.input.edit_modified(False)
            self.sample.set("")
            if self.result:
                self.result = None
                self.render()
            self.set_status()

    def set_status(self):
        size = len(self.content())
        if size > LIMIT:
            text = f"Limit exceeded. Please use up to {LIMIT:,} characters."
        elif self.sample.get():
            text = "Fictional sample   •   Use New check for your post."
        elif size:
            text = f"{size:,} characters   •   " + ("Checked locally" if self.result else "Ready to check")
        else:
            text = "Paste the full job ad or recruiter message below."
        self.status.config(text=text, fg=RED if size > LIMIT else MUTED)

    def scan(self, event=None):
        text = self.content()
        self.result = analyze(text) if text.strip() and len(text) <= LIMIT else None
        self.set_status()
        self.render()
        return "break"

    def render(self):
        for tag in ("strong", "review"):
            self.input.tag_remove(tag, "1.0", "end")
        self.save.config(state="normal" if self.result else "disabled")
        box = self.details
        box.config(state="normal")
        box.delete("1.0", "end")
        color, tint = INK, PAPER
        title, count = "Ready to check", ""
        advice = "Paste a post on the left and choose Check job post."
        hi = self.hindi.get()
        if self.result:
            title = self.result.label
            advice = self.result.advice[hi]
            n = len(self.result.findings)
            count = f"{n} flag" if n == 1 else f"{n} flags"
            if title == "High risk":
                color, tint = RED, "#FFF0EC"
            elif title == "Review needed":
                color, tint = AMBER, "#FFF5DB"
            elif title == "No flags found":
                color, tint = TEAL, "#E2F6F2"
            text = self.content()
            for hit in self.result.findings:
                rule = hit.rule
                tag = "strong" if rule.strong else "review"
                self.input.tag_add(tag, f"1.0+{hit.start}c", f"1.0+{hit.end}c")
                box.insert("end", "HIGH RISK\n" if rule.strong else "CHECK THIS\n", tag)
                box.insert("end", rule.title + "\n", "heading")
                box.insert("end", (rule.hinglish if hi else rule.english) + "\n", "tip")
                link = "link_" + rule.key
                box.insert("end", "“" + text[hit.start:hit.end] + "”\n", ("quote", link))
                box.tag_bind(link, "<Button-1>", lambda e, h=hit: self.jump(h))
                box.tag_bind(link, "<Enter>", lambda e: box.config(cursor="hand2"))
                box.tag_bind(link, "<Leave>", lambda e: box.config(cursor="arrow"))
        if not self.result or not self.result.findings:
            box.insert("end", "BEFORE YOU APPLY\n", "neutral")
            for name, en, hin in (
                ("Check the vacancy", "Find the same role on the employer’s own site.", "Company ki website par wahi role check karo."),
                ("Confirm the recruiter", "Use a contact you found independently.", "Company ka contact khud dhoondo aur HR se confirm karo."),
                ("Protect your details", "Never send an OTP, PIN or payment to a recruiter.", "Recruiter ko OTP, PIN ya paise mat bhejo.")):
                box.insert("end", name + "\n", "heading")
                box.insert("end", (hin if hi else en) + "\n\n", "tip")
        self.banner.config(bg=tint)
        self.verdict.config(text=title, bg=tint, fg=color)
        self.count.config(text=count, bg=tint, fg=color)
        self.guidance.config(text=advice)
        box.yview_moveto(0)
        box.config(state="disabled")

    def jump(self, hit):
        self.input.focus_set()
        self.input.tag_remove("sel", "1.0", "end")
        self.input.tag_add("sel", f"1.0+{hit.start}c", f"1.0+{hit.end}c")
        self.input.see(f"1.0+{hit.start}c")

    def open_file(self):
        name = filedialog.askopenfilename(title="Open a UTF-8 job post", filetypes=[("Text files", "*.txt")])
        if not name:
            return
        try:
            with open(name, encoding="utf-8-sig") as stream:
                text = stream.read(LIMIT + 1)
            if len(text) > LIMIT:
                raise ValueError(f"Use up to {LIMIT:,} characters per job post.")
            if not text.strip():
                raise ValueError("This file is empty.")
            if self.content().strip() and self.content() not in SAMPLES.values():
                if not messagebox.askyesno("Open post", "Replace the current text with the selected file?"):
                    return
            self.replace(text)
        except (OSError, ValueError) as error:
            messagebox.showerror("Cannot open file", str(error))

    def export(self):
        if not self.result:
            return
        name = filedialog.asksaveasfilename(title="Save findings without the original post",
                    initialfile="JobCheck_report.txt", defaultextension=".txt", filetypes=[("Text", "*.txt")])
        if name:
            try:
                report = make_report(self.result, self.hindi.get())
                if self.sample.get():
                    report = "FICTIONAL EXAMPLE\n" + report
                Path(name).write_text(report, encoding="utf-8")
                messagebox.showinfo("Saved", "Report saved without the original post.")
            except OSError as error:
                messagebox.showerror("Cannot save report", str(error))

    def batch(self):
        name = filedialog.askopenfilename(title="Choose a UTF-8 CSV with a description column",
                                          filetypes=[("CSV", "*.csv")])
        if not name:
            return
        try:
            path = Path(name)
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            try:
                rows = scan_csv(path)
            finally:
                self.root.config(cursor="")
            high = sum(row[1] == "High risk" for row in rows[1:])
            review = sum(row[1] == "Review needed" for row in rows[1:])
            summary = f"{len(rows)-1} records checked. {high} high risk and {review} needing review."
            if not messagebox.askyesno("CSV results", summary + "\n\nSave the findings to a new CSV file?"):
                return
            dest = filedialog.asksaveasfilename(initialfile=path.stem + "_results.csv",
                                    defaultextension=".csv", filetypes=[("CSV", "*.csv")])
            if not dest:
                return
            if Path(dest).exists() and path.samefile(dest):
                raise ValueError("Choose a different name to keep the original posts intact.")
            with open(dest, "w", encoding="utf-8-sig", newline="") as stream:
                csv.writer(stream).writerows(rows)
            messagebox.showinfo("Saved", "The record number starts at 1 for the first job below the header.")
        except (OSError, ValueError, csv.Error) as error:
            messagebox.showerror("CSV error", str(error))

    def help(self):
        window = tk.Toplevel(self.root)
        window.title("How JobCheck works")
        window.geometry("585x500")
        window.minsize(400, 360)
        window.transient(self.root)
        box = text_area(window)
        box.tag_configure("title", font=font(18, True), foreground=TEAL, spacing1=10)
        for heading, text in (
            ("Check a message", "Choose New check, paste the full job description and press Ctrl + Enter. "
             "Click an underlined quote to find the evidence on the left. Switch off Hinglish tips for English."),
            ("Read the result", "Each rule counts once. Requests for private codes, an upfront fee or paid likes "
             "trigger High risk. Other clues trigger Review needed. Fewer than eight words with no match "
             "give Too little text. No flags found only means that no pattern matched."),
            ("Limits", "This offline Python program uses phrase patterns in English and Roman Hindi. It can miss "
             "unusual wording or misunderstand a warning. It cannot open links, verify an employer, read a "
             "screenshot or predict a probability of fraud."),
            ("Use a CSV", "Save a UTF-8 CSV with a description header and one job per row. Select Scan CSV. "
             "The exported record number starts at 1 below the header. Limit: 5,000 records or 3 MB per file."),
            ("Privacy", "No network requests or automatic history. Saved reports contain the findings and omit "
             "the original message. Use fictional or anonymised examples for presentations."),
            ("Reference material", "\n\n".join(f"{name}\n{url}" for name, url in zip(SOURCES[::2], SOURCES[1::2])))):
            box.insert("end", heading + "\n", "title")
            box.insert("end", text + "\n")
        box.config(state="disabled")
        window.bind("<Escape>", lambda event: window.destroy())


# 4. Built-in regression checks. The expected results are examples, not accuracy claims.
def self_test():
    cases = [
        (SAMPLES["Joining fee"], "High risk", {"selection", "fee", "chat"}),
        (SAMPLES["Hinglish offer"], "High risk", {"fee", "secret", "tasks", "chat", "pressure"}),
        (SAMPLES["Check the contact"], "Review needed", {"chat", "pressure"}),
        (SAMPLES["No fees"], "No flags found", set()),
        ("Send your UPI PIN to HR now.", "High risk", {"secret"}),
        ("We never ask you to share an OTP or pay any registration fee.", "No flags found", set()),
        ("No registration fee, but pay Rs. 500 to reserve your slot.", "High risk", {"fee"}),
        ("We pay ₹20,000 per month for this junior role.", "No flags found", set()),
        ("No interview fee. Our application fee is zero. Do not share your OTP.", "No flags found", set()),
        ("Registration fee nahi hai. OTP mat bhejna. Company website se apply karo.", "No flags found", set()),
        ("Email us at jobs@gmail.com", "Review needed", {"email"}),
        ("Registration fee ₹800. Training fee ₹200.", "High risk", {"fee"}),
        ("Please upload your Aadhaar card before the interview.", "Review needed", {"documents"}),
        ("No experience required. Work from home as a full-time analyst.", "No flags found", set()),
        ("Guaranteed daily income. Only 3 seats left.", "Review needed", {"earnings", "pressure"}),
        ("https://example.org/job/123", "Too little text", set()),
        ("", "Too little text", set()),
    ]
    for i, (post, label_text, expected) in enumerate(cases, 1):
        result = analyze(post)
        keys = {hit.rule.key for hit in result.findings}
        if result.label != label_text or keys != expected or len(result.findings) != len(expected):
            raise AssertionError(f"Case {i}: got {result.label}, {keys} instead of {label_text}, {expected}")
    print(f"{len(cases)} checks passed.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        self_test()
    else:
        root = tk.Tk()
        app = JobCheck(root)
        root.mainloop()
