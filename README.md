# Gerador de Simulados SAEB / BNCC (LP e Matemática — 5º e 9º Ano)

Aplicação web leve em **FastAPI + Docker (TeX Live) + Gemini API**, otimizada para rodar no **Render (plano gratuito)**, com catálogo atualizado das matrizes INEP/BNCC e banco-base curado de avaliações externas.

## Novidades desta versão
1. **Língua Portuguesa e Matemática (5º e 9º Ano EF)**:
   - Matemática na matriz BNCC recente (`5N1.1`..`5E2.3`, `9N1.1`..`9E2.4`).
   - Língua Portuguesa na matriz BNCC recente (Leitura e Análise Linguística/Semiótica) mapeada aos descritores `D1`–`D21`.
   - Catálogo interativo com busca por código ou palavra-chave e pequenas descrições.
2. **Banco-Base Simplificado (~276 KB)**:
   - 571 itens reais curados dos materiais de referência (SAEB, SARESP, CAED, SPAECE, PAEBES, PROEB, SAEMI, SAEGO etc.), carregados em memória sem banco externo pago.
3. **Cartão-Resposta do Aluno no final da Prova**:
   - Folha com bolhas `(A) (B) (C) (D)` numeradas automaticamente para preenchimento pelos estudantes.
4. **Menu de Edição & Download Direto sem ZIP**:
   - Aba dedicada para revisar/editar questões antes da compilação.
   - Download individual automático dos PDFs (`Prova.pdf` e `Gabarito.pdf` marcados por padrão; `Slides_Correcao.pdf` desmarcado por padrão).

## Como rodar no Render (gratuito)
1. Suba o conteúdo desta pasta para um repositório no GitHub.
2. No Render, crie um **Web Service** conectado ao repositório escolhendo **Docker** e o plano **Free**.
3. Opcionalmente configure `GEMINI_API_KEY` nas variáveis de ambiente (ou deixe cada professor informar sua própria chave gratuita do Google AI Studio na tela).
