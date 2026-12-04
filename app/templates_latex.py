# -*- coding: utf-8 -*-
import re
from typing import List


UNICODE_REPLACEMENTS = {
    "ʃ": "x",
    "ʒ": "j",
    "ŋ": "ng",
    "—": "---",
    "–": "--",
    "“": "``",
    "”": "''",
    "‘": "`",
    "’": "'",
    "…": "...",
    "²": "$^2$",
    "³": "$^3$",
    "¹": "$^1$",
    "°": "$^\\circ$",
    "×": "$\\times$",
    "÷": "$\\div$",
    "≤": "$\\leq$",
    "≥": "$\\geq$",
    "≠": "$\\neq$",
    "≈": "$\\approx$",
    "π": "$\\pi$",
    "√": "$\\sqrt{}$",
    "\u00a0": " ",
}


def sanitize_latex_text(text: str) -> str:
    if not text:
        return ""
    s = str(text).strip()
    s = re.sub(r"\\n(?![A-Za-z])", "\n", s)
    s = re.sub(r"\\r(?![A-Za-z])", "", s)
    s = re.sub(r"\\t(?![A-Za-z])", " ", s)
    s = re.sub(r"\\n(?![A-Za-z])", "\n", s)
    s = re.sub(r"\\r(?![A-Za-z])", "", s)
    s = re.sub(r"\\t(?![A-Za-z])", " ", s)
    for ch, rep in UNICODE_REPLACEMENTS.items():
        s = s.replace(ch, rep)

    # Protege valores monetários (R$, US$) e escapa $ solto se houver quantidade ímpar
    s = re.sub(r"(?<!\\)(R|US)\s*\$", r"\1\\$", s)
    single_dollars = [m.start() for m in re.finditer(r"(?<!\\)(?<!\$)\$(?!\$)", s)]
    if len(single_dollars) % 2 == 1:
        pos = single_dollars[-1]
        s = s[:pos] + r"\$" + s[pos + 1:]

    # Divide preservando blocos matemáticos já delimitados por $...$
    parts = re.split(r"(\$\$.*?\$\$|(?<!\\)\$.*?(?<!\\)\$)", s, flags=re.DOTALL)
    math_token_re = re.compile(
        r"(?:[A-Za-z0-9)\]]+(?:\s*[\^_]\s*(?:\{[^{}]+\}|[A-Za-z0-9+\-]+))+"
        r"|\\(?:d?frac|sqrt|times|div|cdot|pi|pm|leq|geq|neq|approx|angle|triangle)(?:\s*\{[^{}]+\})*)"
    )

    out = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            p = re.sub(r"(?<!\\)%", r"\\%", part)
            p = re.sub(r"(?<!\\)&", r"\\&", p)
            p = re.sub(r"(?<!\\)#", r"\\#", p)
            p = math_token_re.sub(lambda m: f"${m.group(0)}$", p)
            sub_parts = re.split(r"((?<!\\)\$.*?(?<!\\)\$)", p, flags=re.DOTALL)
            for si, sp in enumerate(sub_parts):
                if si % 2 == 0:
                    sp = re.sub(r"(?<!\\)_", r"\_", sp)
                    sp = re.sub(r"(?<!\\)\^", r"\^{}", sp)
                    sub_parts[si] = sp
            p = "".join(sub_parts)
            # Quebras de linha duplas viram parágrafo
            p = p.replace("\r\n", "\n")
            p = re.sub(r"\n{2,}", r"\n\n", p)
            out.append(p)
    return "".join(out)


def build_config_cabecalho(escola_nome: str, logo_filename: str, professor_nome: str, ano_serie: str) -> str:
    escola_esc = sanitize_latex_text(escola_nome)
    prof_esc = sanitize_latex_text(professor_nome)
    ano_esc = sanitize_latex_text(ano_serie)
    return f"""% Configuração gerada automaticamente
\\newcommand{{\\escolaLogo}}{{{logo_filename}}}
\\newcommand{{\\nomeProfessor}}{{{prof_esc}}}
\\newcommand{{\\anoSerie}}{{{ano_esc}}}
\\newcommand{{\\nomeEscola}}{{{escola_esc}}}

\\newcommand{{\\cabecalhoProva}}[3]{{%
    \\noindent
    \\begin{{minipage}}{{0.12\\textwidth}}
        \\centering
        \\IfFileExists{{\\escolaLogo}}{{\\includegraphics[width=2.0cm,height=2.0cm,keepaspectratio]{{\\escolaLogo}}}}{{%
            \\begin{{tikzpicture}}
                \\draw[thick] (0,0) rectangle (1.8,1.8);
                \\node at (0.9,0.9) {{\\small LOGO}};
            \\end{{tikzpicture}}%
        }}
    \\end{{minipage}}%
    \\begin{{minipage}}{{0.88\\textwidth}}
        \\begin{{center}}
            \\textbf{{\\Large #1}} \\\\[0.05cm]
            \\textbf{{\\large #2}} \\\\[0.05cm]
            \\small \\textbf{{Descritores/Habilidades:}} #3
        \\end{{center}}
        \\vspace{{0.1cm}}
        \\textbf{{\\nomeEscola}} \\\\[0.08cm]
        \\textbf{{Professor(a): \\nomeProfessor}} \\hfill \\textbf{{Data:}} \\makebox[2.5cm]{{\\hrulefill}} \\\\[0.12cm]
        \\textbf{{Aluno(a):}} \\makebox[8.5cm]{{\\hrulefill}} \\hfill \\textbf{{Turma: \\anoSerie}} \\makebox[1.5cm]{{\\hrulefill}}
    \\end{{minipage}}
    \\vspace{{0.25cm}}
    \\hrule
}}
"""


def _render_cartao_resposta_tikz(num_questions: int) -> str:
    """Gera bloco LaTeX/TikZ com Cartão-Resposta (bolhas A, B, C, D) para os alunos preencherem."""
    lines = [
        r"",
        r"\vfill",
        r"\begin{center}",
        r"\begin{tikzpicture}",
        r"\node[draw, rounded corners=4pt, thick, inner sep=10pt, fill=gray!5] (card) {",
        r"\begin{minipage}{0.94\textwidth}",
        r"\begin{center}",
        r"{\large\textbf{CARTÃO-RESPOSTA DO(A) ESTUDANTE}} \\[0.1cm]",
        r"{\footnotesize Preencha completamente o círculo correspondente à alternativa escolhida para cada questão.}",
        r"\end{center}",
        r"\vspace{0.15cm}",
        r"\textbf{Nome completo:} \hrulefill \quad \textbf{Turma:} \makebox[2cm]{\hrulefill} \\[0.25cm]",
    ]

    # Organiza em colunas de até 10 questões por bloco (máx 3 blocos lado a lado)
    per_col = 10 if num_questions > 10 else num_questions
    cols = (num_questions + per_col - 1) // max(1, per_col)

    lines.append(r"\begin{center}")
    for col_idx in range(cols):
        start_q = col_idx * per_col + 1
        end_q = min((col_idx + 1) * per_col, num_questions)
        if col_idx > 0:
            lines.append(r"\hspace{0.45cm}")
        lines.append(r"\begin{tabular}[t]{|c|cccc|}")
        lines.append(r"\hline \textbf{Q.} & \textbf{A} & \textbf{B} & \textbf{C} & \textbf{D} \\ \hline")
        for q_i in range(start_q, end_q + 1):
            bolha = r"\tikz[baseline=-0.6ex]\draw[thick] (0,0) circle (0.13cm);"
            lines.append(f"\\textbf{{{q_i:02d}}} & {bolha} & {bolha} & {bolha} & {bolha} \\\\ \\hline")
        lines.append(r"\end{tabular}")
    lines.append(r"\end{center}")
    lines.append(r"\end{minipage}")
    lines.append(r"};")
    lines.append(r"\end{tikzpicture}")
    lines.append(r"\end{center}")
    return "\n".join(lines)


def render_prova_tex(
    header_type: str,
    title: str,
    descritores_str: str,
    questions: List[dict],
    colunas: int = 2,
    incluir_cartao_resposta: bool = True,
) -> str:
    h_type = sanitize_latex_text(header_type)
    t_esc = sanitize_latex_text(title)
    d_esc = sanitize_latex_text(descritores_str)

    lines = [
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{lmodern}",
        r"\IfFileExists{portuguese.ldf}{\usepackage[portuguese]{babel}}{}",
        r"\usepackage{amsmath, amssymb}",
        r"\usepackage{graphicx}",
        r"\usepackage{geometry}",
        r"\usepackage{multicol}",
        r"\usepackage{etoolbox}",
        r"\usepackage{booktabs}",
        r"\usepackage{tikz}",
        r"\usetikzlibrary{shapes.geometric, angles, quotes, calc, positioning, arrows.meta, patterns}",
        r"\usepackage{enumitem}",
        r"\geometry{a4paper, top=1.1cm, bottom=1.2cm, left=1.1cm, right=1.1cm, footskip=0.5cm}",
        r"\input{config_cabecalho.tex}",
        r"\begin{document}",
        "",
        f"\\cabecalhoProva{{{h_type}}}{{{t_esc}}}{{{d_esc}}}",
        r"\vspace{0.2cm}",
    ]

    if colunas == 2:
        lines.extend([
            r"\setlength{\columnseprule}{0.4pt}",
            r"\setlength{\columnsep}{0.6cm}",
            r"\begin{multicols}{2}",
        ])

    lines.append(r"\begin{enumerate}[itemsep=0.55cm, parsep=0.12cm, leftmargin=*]")

    for q in questions:
        desc = sanitize_latex_text(q.get("descritor", "Geral"))
        nivel = sanitize_latex_text(q.get("nivel", "Média"))
        enun = sanitize_latex_text(q.get("enunciado", ""))
        visual = (q.get("visual_tikz") or "").strip()
        alts = q.get("alternativas", ["", "", "", ""])
        a, b, c, d = [sanitize_latex_text(x) for x in (alts + ["", "", "", ""])[:4]]

        max_len = max(len(a), len(b), len(c), len(d))
        if max_len > 36:
            alts_str = f"(A) {a} \\\\[0.08cm]\n    (B) {b} \\\\[0.08cm]\n    (C) {c} \\\\[0.08cm]\n    (D) {d}"
        elif max_len > 16:
            alts_str = f"(A) {a} \\hfill (B) {b} \\\\[0.12cm]\n    (C) {c} \\hfill (D) {d}"
        else:
            alts_str = f"(A) {a} \\hfill (B) {b} \\hfill (C) {c} \\hfill (D) {d}"

        lines.append(f"    \\item \\textbf{{({desc} -- {nivel})}} {enun}")
        if visual:
            lines.append(r"    \begin{center}\vspace{0.05cm}")
            lines.append(visual)
            lines.append(r"    \vspace{0.05cm}\end{center}")
        else:
            lines.append(r"    \\[0.12cm]")
        lines.append(f"    {alts_str}")
        lines.append("")

    lines.append(r"\end{enumerate}")
    if colunas == 2:
        lines.append(r"\end{multicols}")

    if incluir_cartao_resposta and questions:
        lines.append(_render_cartao_resposta_tikz(len(questions)))

    lines.append(r"\end{document}")
    return "\n".join(lines)


def render_slides_tex(title: str, subtitle: str, questions: List[dict]) -> str:
    t_esc = sanitize_latex_text(title)
    sub_esc = sanitize_latex_text(subtitle)
    lines = [
        r"\documentclass[aspectratio=169]{beamer}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\IfFileExists{brazil.ldf}{\usepackage[brazil]{babel}}{}",
        r"\usepackage{etoolbox}",
        r"\usepackage{tikz}",
        r"\usepackage{amsmath, amssymb}",
        r"\usepackage{booktabs}",
        r"\usetikzlibrary{shapes.geometric, angles, quotes, calc, arrows.meta, positioning, patterns}",
        r"\usetheme{default}",
        r"\setbeamertemplate{navigation symbols}{}",
        r"\setbeamercolor{structure}{fg=blue!40!black}",
        r"\setbeamercolor{background canvas}{bg=white}",
        r"\setbeamertemplate{blocks}[rounded][shadow=false]",
        r"\setbeamercolor{block title}{bg=blue!10,fg=blue!50!black}",
        r"\setbeamercolor{block body}{bg=gray!5,fg=black}",
        r"\setbeamercolor{block title example}{bg=green!10,fg=green!40!black}",
        r"\setbeamercolor{block body example}{bg=green!2,fg=black}",
        r"\input{config_cabecalho.tex}",
        f"\\title{{{t_esc} — Correção Comentada}}",
        f"\\subtitle{{{sub_esc}}}",
        r"\author{Professor(a): \nomeProfessor}",
        r"\date{}",
        r"\begin{document}",
        r"\begin{frame}\titlepage\end{frame}",
        ""
    ]

    for idx, q in enumerate(questions, 1):
        qnum = f"{idx:02d}"
        desc = sanitize_latex_text(q.get("descritor", "Geral"))
        nivel = sanitize_latex_text(q.get("nivel", "Média"))
        t_slide = sanitize_latex_text(q.get("titulo_slide", f"Questão {qnum}"))
        enun = sanitize_latex_text(q.get("enunciado", ""))
        visual = (q.get("visual_tikz") or "").strip()
        alts = q.get("alternativas", ["", "", "", ""])
        a, b, c, d = [sanitize_latex_text(x) for x in (alts + ["", "", "", ""])[:4]]
        gab = sanitize_latex_text(q.get("gabarito", "A"))
        res = sanitize_latex_text(q.get("resolucao", ""))
        dists = [sanitize_latex_text(x) for x in q.get("distratores", [])]
        v_corr = (q.get("visual_correcao_tikz") or "").strip()

        max_len = max(len(a), len(b), len(c), len(d))
        if max_len > 36:
            alts_str = f"(A) {a} \\\\[0.1cm]\n(B) {b} \\\\[0.1cm]\n(C) {c} \\\\[0.1cm]\n(D) {d}"
        elif max_len > 16:
            alts_str = f"(A) {a} \\hfill (B) {b} \\\\[0.15cm]\n(C) {c} \\hfill (D) {d}"
        else:
            alts_str = f"(A) {a} \\hfill (B) {b} \\hfill (C) {c} \\hfill (D) {d}"

        lines.append(f"\\begin{{frame}}{{Questão {qnum} -- Descritor {desc} ({nivel})}}")
        lines.append(f"\\begin{{block}}{{{t_slide}}}")
        lines.append(enun)
        lines.append(r"\end{block}")
        if visual:
            lines.append(r"\begin{center}")
            lines.append(visual)
            lines.append(r"\end{center}")
        else:
            lines.append(r"\vspace{0.3cm}")
        lines.append(alts_str)
        lines.append(r"\end{frame}")
        lines.append("")

        lines.append(f"\\begin{{frame}}{{Correção Detalhada -- Questão {qnum}}}")
        lines.append(r"\begin{columns}[c]")
        lines.append(r"\begin{column}{0.60\textwidth}")
        lines.append(f"\\begin{{exampleblock}}{{Análise Pedagógica (Gabarito: {gab})}}")
        lines.append(r"\textbf{Resolução:}\\")
        lines.append(res)
        if dists:
            lines.append(r"\par\vspace{0.15cm}\textbf{Distratores:}")
            lines.append(r"\begin{itemize}")
            for d_item in dists:
                lines.append(f"    \\item {d_item}")
            lines.append(r"\end{itemize}")
        lines.append(r"\end{exampleblock}")
        lines.append(r"\end{column}")
        lines.append(r"\begin{column}{0.38\textwidth}")
        lines.append(r"\centering")
        if v_corr:
            lines.append(v_corr)
        else:
            lines.append(f"\\fbox{{\\parbox{{0.85\\linewidth}}{{\\centering \\textbf{{Gabarito: {gab}}}}}}}")
        lines.append(r"\end{column}")
        lines.append(r"\end{columns}")
        lines.append(r"\end{frame}")
        lines.append("")

    lines.append(r"\end{document}")
    return "\n".join(lines)


def render_gabarito_tex(title: str, questions: List[dict]) -> str:
    t_esc = sanitize_latex_text(title)
    lines = [
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{lmodern}",
        r"\IfFileExists{portuguese.ldf}{\usepackage[portuguese]{babel}}{}",
        r"\usepackage{geometry}",
        r"\usepackage{amsmath, amssymb}",
        r"\usepackage{etoolbox}",
        r"\usepackage{booktabs}",
        r"\geometry{a4paper, top=1.5cm, bottom=1.5cm, left=1.5cm, right=1.5cm}",
        r"\input{config_cabecalho.tex}",
        r"\begin{document}",
        r"\begin{center}",
        f"{{\\Large \\textbf{{Gabarito Oficial — {t_esc}}}}} \\\\[0.1cm]",
        r"\textbf{\nomeEscola} \quad | \quad \textbf{Professor(a): \nomeProfessor} \quad | \quad \textbf{Turma: \anoSerie}",
        r"\end{center}",
        r"\vspace{0.3cm}\hrule\vspace{0.4cm}",
        r"\begin{center}",
        r"\begin{tabular}{@{}c c l l l@{}}",
        r"\toprule \textbf{Questão} & \textbf{Gabarito} & \textbf{Habilidade/Descritor} & \textbf{Nível} & \textbf{Referência} \\ \midrule"
    ]
    for idx, q in enumerate(questions, 1):
        gab = sanitize_latex_text(q.get("gabarito", "A"))
        desc = sanitize_latex_text(q.get("descritor", "Geral"))
        nivel = sanitize_latex_text(q.get("nivel", "Média"))
        banca = sanitize_latex_text(q.get("banca_inspiracao", "SAEB"))
        lines.append(f"{idx:02d} & \\textbf{{{gab}}} & {desc} & {nivel} & {banca} \\\\")
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{center}"])

    lines.append(r"\vspace{0.5cm}\subsection*{Resoluções Comentadas}")
    lines.append(r"\begin{enumerate}")
    for idx, q in enumerate(questions, 1):
        gab = sanitize_latex_text(q.get("gabarito", "A"))
        res = sanitize_latex_text(q.get("resolucao", ""))
        lines.append(f"\\item \\textbf{{Gabarito {gab}:}} {res}")
    lines.append(r"\end{enumerate}")
    lines.append(r"\end{document}")
    return "\n".join(lines)
