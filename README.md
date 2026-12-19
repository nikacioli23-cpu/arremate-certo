# Arremate Certo (app para celular)

Radar de leilões de veículos de Curitiba e região. A IA busca a FIPE, aponta os reparos com custo e calcula o lance máximo para lucrar o mínimo que você escolher.

## Como funciona

- **Coleta automática** (`coleta/kuss.py`): o GitHub Actions lê os próximos leilões do Claudio Kuss às 6h, 12h e 18h (horário de Curitiba) e grava `public/data/lots.json`.
- **Avaliação pela IA** (`coleta/avaliar.py`): logo depois, avalia com o Claude os lotes novos (até 120 por execução) e grava `public/data/avaliacoes.json`. Lote já avaliado não é avaliado de novo.
- **App** (`public/`): PWA que se instala na tela inicial do celular e abre sem internet com os últimos dados. Favoritos, laudos e ajustes ficam salvos no aparelho.
- **IA sob demanda** (`api/`): na Vercel, o botão "Avaliar com IA" e o Consultor chamam o Claude. Protegido pela senha `APP_SENHA`.

## Configuração (sem chave de API)

1. **Vercel**: entre em https://vercel.com/new com a sua conta do GitHub, importe este repositório (Framework: Other, sem build) e clique em Deploy. Não precisa de variável nenhuma.
2. **GitHub Actions**: em Actions → "Coleta e avaliação dos lotes" → Run workflow para a primeira coleta. Depois ele roda sozinho às 6h, 12h e 18h e a Vercel publica os lotes novos.
3. **No celular**: abra o endereço da Vercel. Android (Chrome): menu ⋮ → Instalar app. iPhone (Safari): Compartilhar → Adicionar à Tela de Início.

Sem chave, a avaliação pela IA e o Consultor ficam no app do Claude (https://claude.ai/artifact/1xqisCf951XeVvWHzEubaj), que usa o seu login do Claude. O app do celular mostra um botão que abre lá.

### Opcional: IA dentro do app do celular

Se um dia quiser a IA direto no app (avaliação automática no servidor), crie uma chave em https://platform.claude.com/settings/keys, cadastre `ANTHROPIC_API_KEY` nos secrets do GitHub Actions e, na Vercel, `ANTHROPIC_API_KEY` e `APP_SENHA`. Isso é cobrado à parte do plano do Claude.

## Custos (só com chave de API)

A IA usa o Claude Opus 5.5 (US$ 4 por milhão de tokens de entrada, US$ 20 de saída) com busca na web para a FIPE. Cada avaliação de lote custa em torno de US$ 0,10 a 0,20 (estimativa; confira no painel da Anthropic depois da primeira rodada). Um leilão de ~475 lotes sai entre US$ 50 e 90 na primeira vez; depois só os lotes novos são cobrados. Para limitar, mude `MAX_LOTES` no workflow. GitHub Actions (repositório privado, ~2.000 min/mês grátis) e Vercel Hobby cobrem o resto.

## Rodar no computador

```bash
pip install -r requirements.txt
ant auth login          # ou: export ANTHROPIC_API_KEY=...
python coleta/kuss.py && python coleta/avaliar.py
cd public && python -m http.server 8000
```

Copart e Sodré Santoro bloqueiam leitura automática e aparecem só como link.
