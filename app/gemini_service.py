# -*- coding: utf-8 -*-
import json
import os
import random
from typing import List, Optional
from pydantic import BaseModel, Field
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

APP_DIR = os.path.dirname(__file__)
CATALOGO_PATH = os.path.join(APP_DIR, "saeb_catalogo.json")
BANCO_PATH = os.path.join(APP_DIR, "saeb_banco_base.json")

with open(CATALOGO_PATH, "r", encoding="utf-8") as _f:
    SAEB_CATALOGO = json.load(_f)

with open(BANCO_PATH, "r", encoding="utf-8") as _f:
    SAEB_BANCO_BASE = json.load(_f)


class QuestionItem(BaseModel):
    descritor: str = Field(description="Código do descritor/habilidade (ex: 9N2.3, 5G1.4, 5LP-L-R2)")
    nivel: str = Field(description="Fácil, Média ou Difícil")
    banca_inspiracao: str = Field(default="SAEB", description="Banca/avaliação de referência (ex: SAEB, SARESP, CAED, SPAECE, PAEBES)")
    titulo_slide: str = Field(description="Título curto do tópico para o slide Beamer")
    enunciado: str = Field(description="Enunciado completo da questão (em LP, inclua o texto de apoio curto/médio antes da pergunta). Use LaTeX $...$ para expressões matemáticas.")
    visual_tikz: Optional[str] = Field(
        default="",
        description="Código TikZ ou tabular LaTeX opcional (sem \\begin{center}) se a questão precisar de figura, gráfico ou tabela. Vazio se não precisar."
    )
    alternativas: List[str] = Field(description="Exatamente 4 alternativas (A, B, C, D) sem o prefixo '(A)'")
    gabarito: str = Field(description="Letra correta: A, B, C ou D")
    resolucao: str = Field(description="Resolução comentada passo a passo (em Matemática use $...$ e \\\\)")
    distratores: List[str] = Field(description="Lista explicando por que as 3 alternativas erradas são distratores comuns")
    visual_correcao_tikz: Optional[str] = Field(
        default="",
        description="Esquema visual ou resumo compacto em TikZ para a coluna direita do slide de correção (opcional)"
    )


class ExamResponse(BaseModel):
    questoes: List[QuestionItem]


def _resolve_d_codes(disciplina: str, ano_serie: str, selected_codes: List[str]) -> dict:
    """Mapeia cada código selecionado do catálogo para seus códigos no saeb_banco_base.json e descrição."""
    eixos = SAEB_CATALOGO.get(disciplina, {}).get(ano_serie, {})
    code_info = {}
    for eixo, items in eixos.items():
        for it in items:
            code = it[0]
            desc = it[1]
            d_map = it[2] if len(it) > 2 else [code]
            code_info[code] = {"descricao": desc, "d_map": d_map, "eixo": eixo}

    resolved = {}
    for c in selected_codes:
        c = c.strip()
        if not c:
            continue
        if c in code_info:
            resolved[c] = code_info[c]
        else:
            resolved[c] = {"descricao": c, "d_map": [c], "eixo": "Geral"}
    return resolved


def buscar_referencias_banco(
    disciplina: str,
    ano_serie: str,
    selected_codes: List[str],
    max_itens: int = 8,
) -> tuple[str, str]:
    """Seleciona exemplos variados de múltiplas bancas no banco-base leve."""
    banco_disc = SAEB_BANCO_BASE.get(disciplina, {}).get(ano_serie, {})
    resolved = _resolve_d_codes(disciplina, ano_serie, selected_codes)

    pool = []
    for code, info in resolved.items():
        for d_code in info["d_map"]:
            for item in banco_disc.get(d_code, []):
                pool.append((code, info["descricao"], d_code, item))

    if not pool:
        # Fallback: pega amostra aleatória da mesma disciplina/ano
        for d_code, items in banco_disc.items():
            for item in items[:1]:
                pool.append((d_code, d_code, d_code, item))

    random.shuffle(pool)
    # Prioriza diversidade de bancas e de descritores
    chosen = []
    used_bancas = set()
    used_codes = set()
    for entry in pool:
        if len(chosen) >= max_itens:
            break
        code, _, _, item = entry
        if item["banca"] not in used_bancas or code not in used_codes:
            chosen.append(entry)
            used_bancas.add(item["banca"])
            used_codes.add(code)

    for entry in pool:
        if len(chosen) >= max_itens:
            break
        if entry not in chosen:
            chosen.append(entry)

    descritores_texto = "\n".join(
        f"- {code}: {info['descricao']}" for code, info in resolved.items()
    )
    refs_texto = "\n\n".join(
        f"[Ref. {code} | Origem: {item['banca']} ({d_code})]\n{item['texto'][:950]}"
        for code, _, d_code, item in chosen
    )
    return descritores_texto, refs_texto


def generate_questions_with_gemini(
    api_key: str,
    disciplina: str,
    ano_serie: str,
    descritores_codes: List[str],
    descritores_texto_livre: str,
    qtd_questoes: int,
    dificuldade: str,
    banco_referencia: str = "",
    incluir_tikz: bool = True,
    usar_banco_base: bool = True,
) -> List[dict]:
    client = genai.Client(api_key=api_key)

    descritores_catalogo_str, refs_banco_str = ("", "")
    if descritores_codes:
        descritores_catalogo_str, refs_banco_str = buscar_referencias_banco(
            disciplina, ano_serie, descritores_codes, max_itens=min(10, max(5, qtd_questoes))
        )

    lista_habilidades = descritores_catalogo_str or descritores_texto_livre or "Habilidades gerais da matriz SAEB/BNCC"

    if disciplina == "Matemática":
        tikz_instr = (
            "Sempre que a questão envolver geometria, plano cartesiano, gráficos, reta numérica, tabelas ou diagramas, "
            "inclua um código TikZ/tabular válido e compacto (ex.: \\begin{tikzpicture}[scale=0.6]...\\end{tikzpicture}) "
            "em 'visual_tikz' usando apenas bibliotecas padrão (shapes.geometric, angles, quotes, calc, positioning, arrows.meta)."
            if incluir_tikz
            else "Deixe 'visual_tikz' vazio."
        )
        disc_instr = (
            "- REGRA CRÍTICA DE LATEX: TODA expressão matemática, potência ($5^3$), índice ($a_1$), fração ($\\dfrac{a}{b}$), "
            "raiz ($\\sqrt{2}$) ou grau ($90^\\circ$), INCLUSIVE DENTRO DAS ALTERNATIVAS, deve estar entre cifrões $...$. "
            "Para reais use R\\$ 50,00 e para porcentagem use 50\\%."
        )
    else:
        tikz_instr = (
            "Se a questão envolver tabela informativa, gráfico de barras simples ou esquema textual comparativo, "
            "você pode incluir um tabular ou TikZ compacto em 'visual_tikz'. Para textos narrativos, notícias, poemas ou crônicas, deixe 'visual_tikz' vazio."
            if incluir_tikz
            else "Deixe 'visual_tikz' vazio."
        )
        disc_instr = (
            "- REGRA DE LÍNGUA PORTUGUESA: Inclua textos de apoio autênticos, curtos ou médios (crônica, notícia, poema, artigo de opinião, "
            "verbete, sinopse, bilhete, diálogo/tirinha descrita) diretamente no 'enunciado', variando os gêneros textuais entre as questões. "
            "Nunca dependa de uma imagem externa inexistente ('observe a figura abaixo' sem fornecer a tabela/texto). "
            "Não use símbolos fonéticos IPA como ʃ; escreva em português padrão."
        )

    ref_parts = []
    if usar_banco_base and refs_banco_str:
        ref_parts.append(
            "EXEMPLOS REAIS DE AVALIAÇÕES EXTERNAS (SAEB, SARESP, CAED, SPAECE, PAEBES, PROEB etc.) EXTRAÍDOS DO BANCO BASE:\n"
            + refs_banco_str
        )
    if banco_referencia.strip():
        ref_parts.append("REFERÊNCIA ADICIONAL DO PROFESSOR:\n" + banco_referencia.strip()[:5000])

    ref_block = ""
    if ref_parts:
        ref_block = (
            "\n\n"
            + "\n\n".join(ref_parts)
            + "\n\nUse essas referências como inspiração para variar estilos, gêneros, contextos e níveis cognitivos entre "
            "SAEB, SARESP, CAED e avaliações estaduais, criando questões inéditas ou adaptadas com alta qualidade."
        )

    prompt = f"""Você é um especialista em elaboração de avaliações educacionais brasileiras no padrão SAEB/BNCC (INEP), SARESP e CAED.
Gere exatamente {qtd_questoes} questões de múltipla escolha (4 alternativas: A, B, C, D) para:
- Disciplina: {disciplina}
- Ano/Série: {ano_serie}
- Habilidades / Descritores selecionados:
{lista_habilidades}
- Perfil de dificuldade: {dificuldade}

Regras obrigatórias:
1. Escreva tudo em português do Brasil, claro, contextualizado e adequado à faixa etária ({ano_serie}).
2. Distribua as questões de forma equilibrada entre os descritores selecionados e varie o estilo entre bancas externas (SAEB, SARESP, CAED, SPAECE, PAEBES), registrando o estilo em 'banca_inspiracao'.
3. {disc_instr}
4. {tikz_instr}
5. As 4 alternativas em 'alternativas' NÃO devem conter '(A)', '(B)', etc. no início; apenas o texto/valor da opção.
6. Verifique rigorosamente a resposta para que o 'gabarito' corresponda exatamente à alternativa correta.
7. Para cada questão, forneça 'resolucao' clara e 'distratores' explicando o erro típico de cada alternativa incorreta.{ref_block}"""

    response = client.models.generate_content(
        model="gemini-3.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ExamResponse,
            temperature=0.7,
        ),
    )

    data = json.loads(response.text)
    questoes = data.get("questoes", [])
    for q in questoes:
        alts = q.get("alternativas", [])
        if len(alts) < 4:
            alts.extend([""] * (4 - len(alts)))
        q["alternativas"] = alts[:4]
        gab = str(q.get("gabarito", "A")).strip().upper()
        q["gabarito"] = gab[0] if gab and gab[0] in ("A", "B", "C", "D") else "A"
    return questoes
