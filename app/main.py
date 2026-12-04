# -*- coding: utf-8 -*-
import base64
import json
import os
import subprocess
import tempfile
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from .gemini_service import (
    SAEB_BANCO_BASE,
    SAEB_CATALOGO,
    generate_questions_with_gemini,
)
from .templates_latex import (
    build_config_cabecalho,
    render_gabarito_tex,
    render_prova_tex,
    render_slides_tex,
)

app = FastAPI(title="Gerador de Simulados SAEB (LP e Matemática — 5º e 9º Ano)")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@app.get("/", response_class=HTMLResponse)
def index():
    with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/health")
def health():
    has_server_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    return {"status": "ok", "has_server_key": has_server_key}


@app.get("/api/catalogo")
def get_catalogo():
    stats = {}
    for disc, anos in SAEB_BANCO_BASE.items():
        stats[disc] = {}
        for ano, descs in anos.items():
            total_itens = sum(len(v) for v in descs.values())
            bancas = sorted({it["banca"] for v in descs.values() for it in v})
            stats[disc][ano] = {
                "descritores_banco": len(descs),
                "total_itens": total_itens,
                "bancas": bancas[:12],
            }
    return {"catalogo": SAEB_CATALOGO, "banco_stats": stats}


@app.post("/api/generate-questions")
async def api_generate_questions(
    disciplina: str = Form("Matemática"),
    ano_serie: str = Form("9º Ano"),
    descritores_codes_json: str = Form("[]"),
    descritores: str = Form(""),
    qtd_questoes: int = Form(10),
    dificuldade: str = Form("Equilibrada (Fácil, Média e Difícil)"),
    banco_referencia: str = Form(""),
    incluir_tikz: bool = Form(True),
    usar_banco_base: bool = Form(True),
    api_key: Optional[str] = Form(None),
):
    key = (api_key or "").strip() or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="Informe uma chave da Gemini API (Google AI Studio) ou configure GEMINI_API_KEY no servidor.",
        )
    if not (1 <= qtd_questoes <= 30):
        raise HTTPException(status_code=400, detail="A quantidade de questões deve estar entre 1 e 30.")

    try:
        codes = json.loads(descritores_codes_json) if descritores_codes_json else []
    except Exception:
        codes = []

    try:
        questoes = generate_questions_with_gemini(
            api_key=key,
            disciplina=disciplina,
            ano_serie=ano_serie,
            descritores_codes=codes,
            descritores_texto_livre=descritores,
            qtd_questoes=qtd_questoes,
            dificuldade=dificuldade,
            banco_referencia=banco_referencia,
            incluir_tikz=incluir_tikz,
            usar_banco_base=usar_banco_base,
        )
        return {"questoes": questoes}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar questões com Gemini: {str(e)}")


def run_pdflatex(workdir: str, tex_filename: str):
    for _ in range(2):
        proc = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex_filename],
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            tail = "\n".join(proc.stdout.splitlines()[-25:])
            raise RuntimeError(f"Falha ao compilar {tex_filename}:\n{tail}")


@app.post("/api/compile-pdfs")
async def api_compile_pdfs(
    escola_nome: str = Form("EMEF Prof. Francisco de Paula Santos"),
    professor_nome: str = Form("Heron Gonzalez"),
    disciplina: str = Form("Matemática"),
    ano_serie: str = Form("9º Ano"),
    tipo_avaliacao: str = Form("Simulado Diagnóstico - SAEB"),
    titulo_prova: str = Form("Simulado de Matemática"),
    descritores_str: str = Form("Geral"),
    questoes_json: str = Form(...),
    incluir_prova: bool = Form(True),
    incluir_gabarito: bool = Form(True),
    incluir_slides: bool = Form(False),
    incluir_cartao_resposta: bool = Form(True),
    layout_colunas: str = Form("auto"),
    logo_file: Optional[UploadFile] = File(None),
):
    try:
        questoes = json.loads(questoes_json)
    except Exception:
        raise HTTPException(status_code=400, detail="JSON de questões inválido.")

    if not questoes:
        raise HTTPException(status_code=400, detail="Nenhuma questão informada para compilar.")

    if layout_colunas == "1":
        colunas = 1
    elif layout_colunas == "2":
        colunas = 2
    else:
        colunas = 1 if disciplina == "Língua Portuguesa" else 2

    with tempfile.TemporaryDirectory(prefix="saeb_pdf_") as tmpdir:
        logo_filename = "LOGO_ESCOLA.png"
        if logo_file is not None and logo_file.filename:
            ext = os.path.splitext(logo_file.filename)[1].lower() or ".png"
            logo_filename = f"LOGO_ESCOLA{ext}"
            with open(os.path.join(tmpdir, logo_filename), "wb") as f:
                f.write(await logo_file.read())

        config_tex = build_config_cabecalho(escola_nome, logo_filename, professor_nome, ano_serie)
        with open(os.path.join(tmpdir, "config_cabecalho.tex"), "w", encoding="utf-8") as f:
            f.write(config_tex)

        outputs = []
        try:
            if incluir_prova:
                with open(os.path.join(tmpdir, "Prova.tex"), "w", encoding="utf-8") as f:
                    f.write(
                        render_prova_tex(
                            tipo_avaliacao,
                            titulo_prova,
                            descritores_str,
                            questoes,
                            colunas=colunas,
                            incluir_cartao_resposta=incluir_cartao_resposta,
                        )
                    )
                run_pdflatex(tmpdir, "Prova.tex")
                outputs.append(("Prova.pdf", "Prova.pdf"))

            if incluir_gabarito:
                with open(os.path.join(tmpdir, "Gabarito.tex"), "w", encoding="utf-8") as f:
                    f.write(render_gabarito_tex(titulo_prova, questoes))
                run_pdflatex(tmpdir, "Gabarito.tex")
                outputs.append(("Gabarito.pdf", "Gabarito.pdf"))

            if incluir_slides:
                with open(os.path.join(tmpdir, "Slides_Correcao.tex"), "w", encoding="utf-8") as f:
                    f.write(
                        render_slides_tex(
                            titulo_prova,
                            f"{disciplina} — {ano_serie} ({tipo_avaliacao})",
                            questoes,
                        )
                    )
                run_pdflatex(tmpdir, "Slides_Correcao.tex")
                outputs.append(("Slides_Correcao.pdf", "Slides_Correcao.pdf"))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

        if not outputs:
            raise HTTPException(status_code=400, detail="Selecione ao menos um PDF para compilar.")

        files_payload = []
        for out_name, path_name in outputs:
            with open(os.path.join(tmpdir, path_name), "rb") as pf:
                b64 = base64.b64encode(pf.read()).decode("ascii")
            files_payload.append({"filename": out_name, "content_base64": b64})

        return {"files": files_payload}
