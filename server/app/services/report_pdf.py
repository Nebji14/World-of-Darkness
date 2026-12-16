"""Mise en page du résumé d'une partie en PDF, aux couleurs de la campagne."""

from pathlib import Path

from fpdf import FPDF

from app.domain.reports import (
    FORMER_PLAYER_LABEL,
    Participant,
    PlayedGame,
    Report,
    duration,
    hour,
    long_date,
    visits,
)

_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_PAPER = (247, 240, 225)
_INK = (45, 33, 26)
_COPPER = (150, 88, 48)
_FAINT = (125, 106, 88)
_MARGIN = 22
_LINE = 6.2


class _Document(FPDF):
    """Page de parchemin, encadrée d'un filet, avec le numéro en pied de page."""

    def header(self) -> None:
        self.set_fill_color(*_PAPER)
        self.rect(0, 0, self.w, self.h, style="F")
        self.set_draw_color(*_COPPER)
        self.set_line_width(0.4)
        self.rect(9, 9, self.w - 18, self.h - 18)
        self.set_line_width(0.15)
        self.rect(10.5, 10.5, self.w - 21, self.h - 21)

    def footer(self) -> None:
        self.set_y(-20)
        self.set_font("Cinzel", "", 8)
        self.set_text_color(*_COPPER)
        self.cell(0, 5, f"LAST DAYS  ·  {self.page_no()}", align="C")


def render_pdf(game: PlayedGame, report: Report, participants: list[Participant]) -> bytes:
    """Compose le PDF : titre, date et horaires, joueurs présents, puis le résumé."""
    pdf = _Document(format="A4")
    pdf.add_font("Cinzel", "", _FONTS / "Cinzel-Bold.ttf")
    pdf.add_font("Cinzel", "B", _FONTS / "Cinzel-Black.ttf")
    pdf.add_font("Cormorant", "", _FONTS / "CormorantGaramond-Medium.ttf")
    pdf.add_font("Cormorant", "B", _FONTS / "CormorantGaramond-Bold.ttf")
    pdf.add_font("Cormorant", "I", _FONTS / "CormorantGaramond-MediumItalic.ttf")
    pdf.set_title(report.title)
    pdf.set_lang("fr")
    pdf.set_margins(_MARGIN, _MARGIN)
    pdf.set_auto_page_break(True, margin=28)
    pdf.add_page()
    _heading(pdf, game, report.title)
    _present(pdf, participants)
    _body(pdf, report.body)
    return bytes(pdf.output())


def _heading(pdf: FPDF, game: PlayedGame, title: str) -> None:
    pdf.set_text_color(*_COPPER)
    pdf.set_font("Cinzel", "B", 11)
    pdf.set_char_spacing(3)
    _centered(pdf, "HUNTER", 8)
    pdf.set_char_spacing(0)
    pdf.ln(4)
    pdf.set_text_color(*_INK)
    pdf.set_font("Cinzel", "B", 22)
    _centered(pdf, title, 10)
    pdf.ln(2)
    pdf.set_text_color(*_FAINT)
    pdf.set_font("Cormorant", "I", 13)
    length = duration(game.ended_at - game.started_at)
    _centered(
        pdf,
        f"{long_date(game.started_at)}, de {hour(game.started_at)} à {hour(game.ended_at)}"
        f" ({length})",
        7,
    )
    _rule(pdf)


def _present(pdf: FPDF, participants: list[Participant]) -> None:
    if not participants:
        return
    _subtitle(pdf, "Joueurs présents")
    for player in participants:
        name = player.name or FORMER_PLAYER_LABEL
        label = f"{name}, {player.character}" if player.character else name
        _paragraph(pdf, f"•  **{_plain(label)}** : {visits(player)}", indent=3)
    _rule(pdf)


def _body(pdf: FPDF, body: str) -> None:
    """Met en page le Markdown simple du résumé : titres, listes, paragraphes et gras."""
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("#"):
            _subtitle(pdf, line.lstrip("#").strip().replace("**", ""))
        elif line.startswith(("- ", "* ")):
            _paragraph(pdf, f"•  {line[2:].strip()}", indent=3)
        elif line:
            _paragraph(pdf, line)
            pdf.ln(2)


def _subtitle(pdf: FPDF, text: str) -> None:
    if not text:
        return
    # Un titre ne reste pas seul en bas de page.
    if pdf.will_page_break(24):
        pdf.add_page()
    pdf.ln(3)
    pdf.set_text_color(*_COPPER)
    pdf.set_font("Cinzel", "", 13)
    pdf.multi_cell(0, 7, text, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)


def _paragraph(pdf: FPDF, text: str, indent: float = 0) -> None:
    pdf.set_text_color(*_INK)
    pdf.set_font("Cormorant", "", 13)
    pdf.set_x(_MARGIN + indent)
    pdf.multi_cell(
        0, _LINE, _bold_only(text), align="L", markdown=True, new_x="LMARGIN", new_y="NEXT"
    )


def _centered(pdf: FPDF, text: str, height: float) -> None:
    pdf.multi_cell(0, height, text, align="C", new_x="LMARGIN", new_y="NEXT")


def _rule(pdf: FPDF) -> None:
    pdf.ln(4)
    pdf.set_draw_color(*_COPPER)
    pdf.set_line_width(0.25)
    middle = pdf.w / 2
    pdf.line(middle - 30, pdf.get_y(), middle + 30, pdf.get_y())
    pdf.ln(3)


def _plain(text: str) -> str:
    return text.replace("*", "")


def _bold_only(text: str) -> str:
    """Neutralise le balisage propre à fpdf2 (italique, souligné, barré, liens)."""
    for mark in ("__", "--", "~~"):
        text = text.replace(mark, mark[0])
    return text.replace("](", "] (")
