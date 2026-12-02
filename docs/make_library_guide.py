# Builds docs/mouseion-library-guide.pdf (A4, for printing):
#   python3 docs/make_library_guide.py docs/mouseion-library-guide.pdf
# Shares its look with docs/make_plan.py. Needs reportlab and the Liberation and DejaVu fonts.
import os
import sys
from xml.sax.saxutils import escape

sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else "docs/mouseion-library-guide.pdf"]
OUT = sys.argv[1]

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether, Preformatted, CondPageBreak)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping

F = "/usr/share/fonts/truetype/"
for name, f in [("Serif", "liberation/LiberationSerif-Regular.ttf"), ("Serif-B", "liberation/LiberationSerif-Bold.ttf"),
                ("Serif-I", "liberation/LiberationSerif-Italic.ttf"), ("Serif-BI", "liberation/LiberationSerif-BoldItalic.ttf"),
                ("Sans", "liberation/LiberationSans-Regular.ttf"), ("Sans-B", "liberation/LiberationSans-Bold.ttf"),
                ("Sym", "dejavu/DejaVuSans.ttf"), ("Mono", "dejavu/DejaVuSansMono.ttf")]:
    pdfmetrics.registerFont(TTFont(name, F + f))
addMapping("Serif", 0, 0, "Serif"); addMapping("Serif", 1, 0, "Serif-B")
addMapping("Serif", 0, 1, "Serif-I"); addMapping("Serif", 1, 1, "Serif-BI")
addMapping("Sans", 0, 0, "Sans"); addMapping("Sans", 1, 0, "Sans-B")

INK = colors.HexColor("#1a1a1a"); MUTED = colors.HexColor("#666666")
LINE = colors.HexColor("#cccccc"); TINT = colors.HexColor("#f3f1ec"); CODEBG = colors.HexColor("#f6f6f4")

body = ParagraphStyle("body", fontName="Serif", fontSize=10.5, leading=14.2, textColor=INK, spaceAfter=5)
small = ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=MUTED)
cell = ParagraphStyle("cell", parent=body, fontSize=9.2, leading=12, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-B", fontSize=8.8)
h1 = ParagraphStyle("h1", fontName="Sans-B", fontSize=22, leading=26, textColor=INK, spaceAfter=4)
sub = ParagraphStyle("sub", fontName="Sans", fontSize=11, leading=15, textColor=MUTED, spaceAfter=14)
h2 = ParagraphStyle("h2", fontName="Sans-B", fontSize=13.5, leading=17, textColor=INK, spaceBefore=12, spaceAfter=6)
h3 = ParagraphStyle("h3", fontName="Sans-B", fontSize=10.5, leading=14, textColor=INK, spaceBefore=7, spaceAfter=3)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=1, spaceAfter=2.5)
check = ParagraphStyle("check", parent=body, leftIndent=17, bulletIndent=0, spaceAfter=3.5,
                       bulletFontName="Sym", bulletFontSize=11)
code = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=10.6, textColor=INK)


def P(t, s=body):
    return Paragraph(t, s)


def C(t):
    """Inline code."""
    return '<font face="Mono" size="8.8">%s</font>' % escape(t)


def bullets(items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


def checks(items):
    return [Paragraph(t, check, bulletText="☐") for t in items]


def block(text):
    t = Table([[Preformatted(text.strip("\n"), code)]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG), ("BOX", (0, 0), (-1, -1), 0.4, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 5),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return [t, Spacer(1, 6)]


def table(rows, widths):
    data = [[P(c, cellb if i == 0 else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                           ("BACKGROUND", (0, 0), (-1, 0), TINT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK)]))
    return t


def note(text):
    t = Table([[P(text, cell)]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TINT), ("BOX", (0, 0), (-1, -1), 0.4, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return [t, Spacer(1, 6)]




def step(title, do, see=None, why=None, tell=None):
    """A numbered step of the trial: what to do, what you should see, what is happening."""
    parts = [P("<b>" + title + "</b>", h3)]
    parts += do if isinstance(do, list) else [P(do)]
    if see:
        parts += [P("<b>You should see:</b> " + see)]
    if why:
        parts += [P("<b>What is happening:</b> " + why, small)]
    if tell:
        parts += note('<b><font face="Sym">▶</font> Tell Claude:</b> ' + tell)
    return [KeepTogether(parts)]


def on_page(c, doc):
    c.saveState(); c.setFont("Sans", 8); c.setFillColor(MUTED)
    c.drawString(20 * mm, 12 * mm, "Mouseion: from a checked text to the website · 2 December 2026")
    c.drawRightString(190 * mm, 12 * mm, "Page %d" % doc.page)
    c.setStrokeColor(LINE); c.line(20 * mm, 16 * mm, 190 * mm, 16 * mm); c.restoreState()


doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=22 * mm,
                      title="Mouseion: from a checked text to the website", author="Mouseion project",
                      subject="The library, master copies, GitHub Desktop and a trial run")
doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)],
                                   onPage=on_page)])
W = 170 * mm
s = []

# ---------------------------------------------------------------- title
s += [P("From a checked text to the website", h1),
      P("The library, GitHub Desktop and a trial run, explained for beginners · Mouseion · 2 December 2026", sub)]
s += [P("In short", h2)]
s += bullets([
    "<b>Your drive is the workshop; GitHub is the library.</b> Scans, OCR and proofreading stay on the drive. "
    "Only finished, checked books travel to GitHub, where they are kept with their whole history and from where "
    "they reach the website.",
    "<b>The checked text files are the master copy.</b> Plain " + C(".txt") + " files, one per book. Everything the "
    "website shows is made from them, so a correction is always made there and nowhere else.",
    "<b>Publishing a book takes three moves:</b> one command that checks the book and copies it into the library, "
    "two clicks in GitHub Desktop (Commit, then Push), and a message to Claude, who puts it on the website.",
    "<b>Before the first real book, do the setup and the trial</b> (sections 5 and 6). It uses a practice text and two planted mistakes, "
    "so you see every step, including what an error looks like, without any risk to the real library.",
])

# ---------------------------------------------------------------- 1
s += [P("1. The words, in plain language", h2)]
s += [table([
    ["Word", "What it means", "Think of it as"],
    ["Repository (“repo”)", "The project folder: the website’s code, the texts and the records, together with the "
     "complete history of every change ever made.", "A shared folder that remembers every earlier version of every file."],
    ["GitHub", "The website that keeps the repository online. Mouseion’s is on your account: <i>nduluu/mouseion</i>. "
     "Free, backed up, and Claude can reach it at any time, even when your Mac is off.", "The library building."],
    ["Your copy", "The copy of the repository on your Mac, in the folder " + C("~/mouseion") + " (you made it on "
     "evening 2 with " + C("git clone") + ").", "Your own desk copy of the library."],
    ["Commit", "One saved step in the history, with a short note such as “Add Mendes’s Iliad”.",
     "Signing and dating a page in the logbook."],
    ["Push", "Sending your new commits from your Mac up to GitHub.", "Posting the signed page to the library."],
    ["Pull", "Fetching other people’s new commits (for example Claude’s) from GitHub down to your Mac.",
     "Collecting the library’s latest pages."],
    ["Branch", "A line of work inside the repository. Ours is called <i>claude/great-hamilton-d1yls8</i>; "
     "you will always use that one.", "One shelf of the library."],
    ["Server", "A computer that is always on and sends the website to readers. Mouseion needs no program on it: "
     "at launch, Cloudflare Pages copies the files from GitHub and sends them out.", "The shop window."],
    ["GitHub Desktop", "A free app that does commit, push and pull with buttons instead of typed commands.",
     "The library’s front desk."],
], [32 * mm, 86 * mm, 52 * mm])]
s += [Spacer(1, 4), P("The key idea: <b>the website is the files in the repository.</b> When a new text file arrives "
                      "on GitHub and Claude adds it to the records, it is on the website.")]

# ---------------------------------------------------------------- 2
s += [KeepTogether([P("2. Where everything lives", h2), table([
    ["Place", "What is kept there", "Why"],
    ["Your drive (the workshop)", "Downloads, page images, OCR output, proofreading, your work cards, and a copy of every "
     "finished book in " + C("library/"), "Big files and unfinished work: your private desk."],
    ["GitHub (the library)", "Finished books with their cards, the website code, the records", "History, backup, and Claude can work with it"],
    ["Cloudflare (the shop window, at launch)", "A copy of GitHub, shown to the public", "Fills itself automatically"],
    ["A second drive (the safe)", "A weekly copy of the whole drive", "If the drive fails, nothing is lost"],
], [42 * mm, 78 * mm, 50 * mm])])]

s += [P("A book’s journey", h3)]
flow = Table([[P("<b>Scans</b><br/>downloaded into " + C("inbox/"), cell), P("→", cell),
               P("<b>OCR</b><br/>the machine’s first guess, in " + C("ocr/"), cell), P("→", cell),
               P("<b>Checked text</b><br/>you correct it: " + C("texts/<id>/01.txt") + " …", cell), P("→", cell),
               P("<b>Library</b><br/>on the drive and on GitHub", cell), P("→", cell),
               P("<b>Website</b><br/>Claude converts and publishes", cell)]],
             colWidths=[30 * mm, 5 * mm, 30 * mm, 5 * mm, 34 * mm, 5 * mm, 30 * mm, 5 * mm, 26 * mm])
flow.setStyle(TableStyle([("BOX", (i, 0), (i, 0), 0.5, LINE) for i in (0, 2, 4, 6, 8)] +
                         [("BACKGROUND", (i, 0), (i, 0), TINT) for i in (0, 2, 4, 6, 8)] +
                         [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
                          ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
s += [flow, Spacer(1, 8)]

# ---------------------------------------------------------------- 3
s += [P("3. The master copy, the card and the source note", h2)]
s += [P("<b>The master copy</b> is the one official version of a text: the checked " + C(".txt") + " files, one per "
        "book (" + C("01.txt") + " is book 1). The website’s own files are made from it automatically. Think of a "
        "photograph’s negative and its prints: a mistake is corrected on the negative, and new prints are made. "
        "Nobody ever corrects a print. Plain text was chosen on purpose: it opens in any program, today and in fifty years.")]
s += [P("<b>The card</b> (" + C("card.yaml") + ") is the book’s paperwork: which edition, who translated it, why it "
        "is public domain, who checked it and when. You already know it: it is your work card, rewritten in the "
        "library’s form when the book is published.")]
s += [P("<b>The source note</b> (" + C("source.yaml") + ") says exactly where the text came from: the address of the "
        "scans, how they were read, and a <i>fingerprint</i> of every file. A fingerprint (SHA-256) is a long code "
        "worked out from a file’s contents; change one letter and the code changes completely. It proves, years later, "
        "that a file is exactly the one that was checked.")]
s += [P("The folders", h3)]
s += [P("On your drive:", small)]
s += block("""
/Volumes/Mouseion/
  inbox/  pages/  ocr/  proof/        the workshop, as before
  texts/mendes-iliad/01.txt …         the checked text you are working on
  cards/mendes-iliad.yaml             the work card
  library/                            finished books
    h/                                first letter of the author (no folder gets too crowded)
      homer/
        author.yaml
        iliad/
          work.yaml
          por-mendes/                 language (3 letters) + translator; never renamed later
            card.yaml
            source.yaml
            01.txt … 24.txt           THE MASTER COPY
""")
s += [P("In your copy of the project (" + C("~/mouseion") + ") and on GitHub:", small)]
s += block("""
mouseion/
  library/          the same as on the drive
  data/works/…      the website's files, made from library/
  pipeline/ tools/  the scripts
""")
s += [P("The ten texts already on the website have been given the same treatment: each now has its master copy, "
        "card and source note in " + C("library/h/homer/") + ". Converting all 240 of their book files to text "
        "and back gives exactly the files the website uses, so nothing was lost.", small)]

s += [KeepTogether([P("Who does what", h3), table([
    ["You", "The scripts", "Claude"],
    ["Proofread the text; fill in the card; run the check; commit and push in GitHub Desktop; tell Claude.",
     C("publish.sh") + " checks the card and the text, then copies the book into the library on the drive and "
     "into your copy of the project.",
     "Converts the master copy into website files, adds the book to the records and its version list, "
     "checks it in the reader, and publishes it."],
], [56 * mm, 57 * mm, 57 * mm])])]

# ---------------------------------------------------------------- 4
s += [P("4. How to write the text files", h2)]
s += [P("UTF-8 text (what TextEdit’s plain-text mode and every modern editor save), one file per book. Copy the "
        "edition <b>exactly</b>: its spelling, punctuation and accents, even where they look old-fashioned or wrong. "
        "Leave out what the printer added around the text: running heads, the page number at the top or bottom of "
        "the page, catchwords. Mark where a page begins instead. Join words that are hyphenated only because a line "
        "ended. Footnotes are left out for now; mention them in the card’s " + C("proof: notes") + ".")]
s += [table([
    ["Write", "Meaning"],
    ["one printed line per line (verse)", "Lines are numbered 1, 2, 3 … by themselves."],
    ["a blank line", "Verse: a gap in the printed text. Prose: a new paragraph."],
    [C("[p. 12]") + " on its own line", "Printed page 12 starts with the next line or paragraph."],
    [C("[p. 12, vol. II]"), "… in volume II (add " + C(", scan 38") + " if you know the scan image number)."],
    [C("[l. 462]") + " on its own line", "Verse: the next line is line 462, where the edition skips numbers. "
     "Prose: the paragraph below corresponds to line 462 of the original."],
    ["a line ending in " + C(" \\"), "Prose only: keep this line break inside the paragraph (a quoted poem, a letter)."],
], [55 * mm, 115 * mm])]
s += [Spacer(1, 4), P("Example: the beginning of a verse book, as it will look in " + C("01.txt") + ":")]
s += block("""
[p. 1]
Cantami, o Diva, del Pelíde Achille
L’ira funesta che infiniti addusse
Lutti agli Achei, molte anzi tempo all’Orco
Generose travolse alme d’eroi,
E di cani e d’augelli orrido pasto
Lor salme abbandonò (così di Giove

[p. 2]
L’alto consiglio s’adempía), da quando
""")
s += [P("The markers must be written exactly as shown, with the full stop and the space. " + C("[p 2]") + " or "
        + C("[P. 2]") + " is caught by the check, which tells you the file and the line.", small)]

# ---------------------------------------------------------------- 5
s += [P("5. One-time setup (evening 6, about 30 minutes)", h2)]
s += [P("Do these steps in order. Keep this chat with Claude open; at each <b><font face='Sym'>▶</font> Tell Claude</b>, send what you see "
        "(copy the Terminal text, or take a screenshot with Shift-Command-4 and drop it into the chat). Claude explains "
        "what it means and what comes next, so you are never on your own with a message you do not understand.")]
s += step("Step 1. Bring your copy of the project up to date",
          [P("Plug in the drive. In Terminal:")] + block("""
cd ~/mouseion
git pull
bash pipeline/make_dirs.sh
~/venvs/mouseion/bin/python pipeline/update_cards.py
"""),
          see=C("git pull") + " lists the new and changed files; " + C("make_dirs.sh") + " now also shows "
          + C("library/") + "; " + C("update_cards.py") + " prints, for each of your cards, which lines it added "
          "(author, folder, format, proof).",
          why="Your copy gets the new scripts. A " + C("library") + " folder appears on the drive. Your cards gain the "
          "new lines, and nothing you already wrote in them is changed.",
          tell="paste everything the four commands printed.")
s += step("Step 2. Install GitHub Desktop",
          "In Safari open <b>desktop.github.com</b> and download GitHub Desktop for macOS (Apple silicon). Open the "
          "downloaded file and drag <i>GitHub Desktop</i> into Applications, then start it.",
          see="a welcome window that offers to sign in.")
s += step("Step 3. Sign in",
          "Click <b>Sign in to GitHub.com</b> (or, later: menu GitHub Desktop → Settings… → Accounts → Sign in). "
          "Your browser opens; sign in with your GitHub account (<i>nduluu</i>) and click <b>Authorize</b>. "
          "Allow the browser to open GitHub Desktop again.",
          see="GitHub Desktop shows your account name.",
          why="This gives GitHub Desktop permission to push to your repository. Your password stays with GitHub; "
          "the app receives a key that you can withdraw at any time on github.com under Settings → Applications.")
s += step("Step 4. Your name on commits",
          "GitHub Desktop asks for a name and an email for your commits (or: Settings… → Git). Use your name. For "
          "the email, choose the address that ends in <i>@users.noreply.github.com</i> if it is offered: commits "
          "can be seen by anyone who can see the repository, and this keeps your private address out of them.")
s += step("Step 5. Add your copy of the project",
          "Menu <b>File → Add Local Repository…</b>, click <b>Choose…</b>, select the folder <i>mouseion</i> in your "
          "home folder, and click <b>Add Repository</b>. Do <b>not</b> choose “Clone”: you already have the copy.",
          see="at the top of the window: <i>Current Repository: mouseion</i>, <i>Current Branch: "
          "claude/great-hamilton-d1yls8</i>, and a button <i>Fetch origin</i>.",
          why="GitHub Desktop now looks after the copy you made on evening 2. If the branch shows another name "
          "(such as <i>main</i>), click it and choose <i>claude/great-hamilton-d1yls8</i>.")
s += step("Step 6. Fetch",
          "Click <b>Fetch origin</b>. If the button then changes to <b>Pull origin</b>, click it too.",
          see="“No local changes” in the middle of the window, and the button back to <i>Fetch origin</i>.",
          why="Fetch asks GitHub whether anything is new; Pull brings it down. Do this at the start of every session, "
          "so your copy always has Claude’s latest work.",
          tell="send a screenshot of the GitHub Desktop window. Claude checks the repository and the branch with you.")

# ---------------------------------------------------------------- 6
s += [P("6. The trial run (evening 7, about 30 minutes, together with Claude)", h2)]
s += [P("The practice text is 21 lines of Monti’s Iliad (already on the website), with its own card. It is marked "
        + C("trial: true") + ", which means the tools will never put it on the website, whatever happens. Two mistakes "
        "are planted in it on purpose: a missing name in the card and a badly written page marker.")]
s += step("T1. Put the practice text on the drive",
          block("""
cd ~/mouseion
cp pipeline/trial/cards/trial-monti.yaml /Volumes/Mouseion/cards/
cp -R pipeline/trial/texts/trial-monti /Volumes/Mouseion/texts/
"""),
          see="nothing (no message means it worked). In Finder, " + C("/Volumes/Mouseion/texts/trial-monti/01.txt")
          + " is there.",
          why="This is exactly where a real book will be when you have finished proofreading it: the card in "
          + C("cards/") + ", the checked text in " + C("texts/<card id>/") + ".")
s += step("T2. Check it",
          block("bash ~/mouseion/pipeline/publish.sh trial-monti --check"),
          see="“2 thing(s) to fix before publishing”: that " + C("proof.checked_by") + " is empty, and that line 9 "
          "of " + C("01.txt") + " looks like a marker but is not written exactly like " + C("[p. 12]") + ".",
          why="The check reads the card and every text file and reports problems in plain words, with the file and the "
          "line. " + C("--check") + " means: look, but copy nothing.",
          tell="paste the output; Claude explains each line before you fix anything.")
s += step("T3. Fix the card",
          block("open -e /Volumes/Mouseion/cards/trial-monti.yaml") + [P("In the " + C("proof:") + " section, write your name between the quotes of " + C('checked_by: ""') +
          ", for example " + C('checked_by: "Your Name"') + ". Save (Command-S) and close.")])
s += step("T4. Fix the page marker",
          block("open -e /Volumes/Mouseion/texts/trial-monti/01.txt") +
          [P("Line 9 reads " + C("[p 2]") + ". Change it to " + C("[p. 2]") + " (with the full stop). Save and close.")],
          why="TextEdit shows plain text here because the file ends in .txt. If you ever see formatting buttons "
          "for a text file, use menu Format → Make Plain Text.")
s += step("T5. Check again",
          block("bash ~/mouseion/pipeline/publish.sh trial-monti --check"),
          see="“This is the practice text (trial: true).” and “Everything is in order.”")
s += step("T6. Publish it into the library",
          block("bash ~/mouseion/pipeline/publish.sh trial-monti"),
          see="two lines beginning “copied to”: one on the drive (" + C("/Volumes/Mouseion/library/h/homer/iliad/ita-trial")
          + ") and one in your copy of the project (" + C("~/mouseion/library/…") + "), then the next steps.",
          why="The script wrote three files in each place: " + C("01.txt") + " (the master copy), " + C("card.yaml")
          + " and " + C("source.yaml") + " (with fingerprints). It also added a line to the card’s log.",
          tell="paste the output, and open " + C("source.yaml") + " in the drive’s library folder together with Claude "
          "to see what a source note looks like.")
s += step("T7. See the change in GitHub Desktop",
          "Switch to GitHub Desktop. On the left, under <b>Changes</b>, three new files are listed under "
          + C("library/h/homer/iliad/ita-trial/") + ". Click " + C("01.txt") + ": the right side shows its lines in "
          "green, which means “added”.",
          why="GitHub Desktop compares your copy with the last saved step and shows every difference: green is added, "
          "red is removed. Nothing has left your Mac yet.")
s += step("T8. Commit",
          "At the bottom left, in <b>Summary</b>, write " + C("Trial: practice text") + " and click <b>Commit to "
          "claude/great-hamilton-d1yls8</b>.",
          see="the Changes list empties, and the top button now reads <i>Push origin</i> with a small 1.",
          why="You have saved one step in the history, on your Mac. The 1 means one commit is waiting to be sent.")
s += step("T9. Push",
          "Click <b>Push origin</b>.",
          see="the button returns to <i>Fetch origin</i>. (If GitHub Desktop says the push was rejected, click "
          "<b>Pull origin</b> first, then Push again: it means Claude saved something meanwhile.)",
          why="Your commit is now on GitHub, in the library, with your name and the date.",
          tell="“The trial is pushed.” Claude finds your commit on GitHub, runs the import tool on it in check mode "
          "(the practice text can only be checked), explains what it would do with a real book, and then removes the "
          "practice text from the library with a commit of its own.")
s += step("T10. Pull Claude’s answer",
          "When Claude says it is done, click <b>Fetch origin</b>, then <b>Pull origin</b>. Then remove the practice "
          "files from the drive:" , )
s += block("""
rm -R /Volumes/Mouseion/library/h/homer/iliad/ita-trial
rm -R /Volumes/Mouseion/texts/trial-monti
rm /Volumes/Mouseion/cards/trial-monti.yaml
""")
s += [P("<b>You should see:</b> in GitHub Desktop’s History tab, your commit and Claude’s, one after the other; the "
        + C("ita-trial") + " folder is gone from " + C("~/mouseion/library") + ". That is the whole cycle: you published, "
        "Claude answered, and your copy caught up.")]
s += note("<b>What the trial taught:</b> where a finished book goes on the drive; how the check reports problems and how "
          "to fix them; what publishing writes; how to read changes, commit and push in GitHub Desktop; and how to "
          "pull Claude’s work. A real book follows exactly the same steps.")

# ---------------------------------------------------------------- 7
s += [P("7. Publishing a real book (after the trial)", h2)]
s += checks([
    "GitHub Desktop: <b>Fetch origin</b> (and Pull, if offered).",
    "The whole text is proofread against the scans, in " + C("/Volumes/Mouseion/texts/<card id>/01.txt") + " …",
    "The card is complete: rights checked (by whom, when), " + C("proof: checked_by") + " and " + C("checked_on") + " filled in.",
    C("bash ~/mouseion/pipeline/publish.sh <card id> --check") + " until it says “Everything is in order”.",
    C("bash ~/mouseion/pipeline/publish.sh <card id>"),
    "GitHub Desktop: Summary “Add &lt;title&gt; (&lt;folder&gt;)”, <b>Commit</b>, <b>Push origin</b>.",
    "Tell Claude. Claude puts it on the website (version 1) and tells you its address.",
])

s += [KeepTogether([P("8. Corrections later", h2), P("A reader reports a misprint, or you find one. Correct it in your checked text on the drive, run "
        + C("publish.sh") + " again (it replaces the book in the library), commit with a summary such as “Correct "
        "misprint in book 3, line 42”, push, and tell Claude what changed. Claude makes it the next version: links to "
        "the earlier version keep showing exactly what they showed, and readers see your note about what changed.")])]

# ---------------------------------------------------------------- 9
s += [P("9. When something goes wrong", h2)]
s += [table([
    ["You see", "What it means", "What to do"],
    ["Drive not found: /Volumes/Mouseion", "The drive is not plugged in, or has another name.", "Plug it in; in Finder check its name."],
    ["Cannot find …/tools/textformat.py", "Your copy of the project is older than the scripts.", "GitHub Desktop: Fetch origin, Pull origin."],
    ["The card cannot be read near line N", "A typing slip in the card: usually a missing space after a colon, or a wrong indent.",
     "Open the card, look at that line; compare with " + C("pipeline/workcard.yaml") + "."],
    ["The card has curly quotes “ ”", "TextEdit replaced straight quotes.", "Edit → Substitutions: untick Smart Quotes; retype the quotes."],
    ["line N is not in UTF-8", "The file was saved in an old text encoding.", "TextEdit: Format → Make Plain Text; save with UTF-8."],
    ["Push rejected", "Claude saved something on GitHub after your last Pull.", "Pull origin, then Push origin again."],
    ["Authentication failed", "GitHub Desktop is not signed in, or the key was withdrawn.", "Settings… → Accounts → Sign in."],
    ["Anything else", "", "Copy the message and send it to Claude."],
], [48 * mm, 62 * mm, 60 * mm])]

doc.build(s)
print("written", OUT)
