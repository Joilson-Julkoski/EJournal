# EJournal

Um jornal pessoal automático: toda manhã ele lê os feeds RSS que você configurar, gera um
resumo de cada matéria com o **Gemini**, monta um **EPUB** e envia pro seu **Kindle** por
email (Gmail SMTP). O arquivo aparece sozinho na biblioteca do dispositivo.

```
feeds RSS → filtra novidades (dedup) → resume no Gemini → monta EPUB → envia pro @kindle.com
```

## Por que EPUB?

O Send-to-Kindle aceita EPUB nativamente desde 2022, então não precisamos de Calibre nem
pandoc — o EPUB é gerado em Python puro com `ebooklib`.

## Instalação

```bash
cd EJournal
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuração

### 1. Segredos (`.env`)

```bash
cp .env.example .env
```

Preencha:

| Variável             | Onde obter                                                                 |
|----------------------|---------------------------------------------------------------------------|
| `GEMINI_API_KEY`     | https://aistudio.google.com/apikey                                        |
| `GMAIL_USER`         | seu email Gmail que vai enviar o jornal                                   |
| `GMAIL_APP_PASSWORD` | https://myaccount.google.com/apppasswords (requer 2FA ativo na conta)     |
| `KINDLE_EMAIL`       | o endereço `@kindle.com` do seu dispositivo (ver passo 3)                 |

> **App Password ≠ sua senha do Gmail.** Ative a verificação em duas etapas na conta Google,
> depois gere uma "Senha de app" exclusiva pra esse script.

### 2. Feeds e opções (`config.toml`)

Edite `config.toml` pra adicionar/remover feeds e ajustar idioma, modelo, janela de tempo,
nº de matérias por feed, etc. Cada feed:

```toml
[[feeds]]
name = "Hacker News"
url = "https://hnrss.org/frontpage"
category = "Tecnologia"
```

### 3. Liberar o envio na Amazon

1. Acesse **Manage Your Content and Devices → Preferences → Personal Document Settings**.
2. Em **Approved Personal Document E-mail List**, adicione o seu `GMAIL_USER`.
3. Em **Send-to-Kindle E-Mail Settings**, copie o endereço `@kindle.com` do dispositivo e
   coloque em `KINDLE_EMAIL` no `.env`.

Sem o passo 2, a Amazon descarta o email silenciosamente.

## Uso

```bash
# Lista as matérias novas, sem chamar LLM / gerar EPUB / enviar:
python -m ejournal.main --dry-run

# Gera o EPUB em out/ mas NÃO envia (e não marca como visto):
python -m ejournal.main --no-send

# Execução completa (resume, gera EPUB, envia, marca como visto):
python -m ejournal.main
```

## Agendamento (cron)

`run.sh` ativa a venv, roda o pipeline e grava log em `logs/`. Torne-o executável e agende:

```bash
chmod +x run.sh
crontab -e
```

Exemplo — todo dia às 7h:

```cron
0 7 * * * /caminho/completo/para/EJournal/run.sh
```

> Use o caminho **absoluto**. O cron roda com ambiente mínimo; por isso `run.sh` ativa a
> venv explicitamente.

## Como funciona o dedup

Cada matéria enviada tem o ID guardado em `state/seen.json`. Numa nova execução, matérias já
enviadas são ignoradas — então rodar duas vezes no mesmo dia não duplica nada. IDs com mais
de 30 dias são podados automaticamente. O estado só é gravado **após** o email ser enviado
com sucesso.

## Estrutura

```
ejournal/
  config.py        carrega config.toml + segredos do .env
  feeds.py         busca/parseia RSS, filtra janela de tempo, normaliza
  state.py         dedup (state/seen.json)
  summarize.py     resumos via Gemini (+ resumo do dia)
  epub_builder.py  monta o EPUB (capítulos por feed, TOC)
  mailer.py        envia o anexo via Gmail SMTP
  main.py          orquestra o pipeline (com --dry-run / --no-send)
```
