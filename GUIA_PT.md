# GUIA — Instagram Stories + Facebook Stories (Português de Portugal)

Este guia é para quem **não é programador**. Explica o que o projeto faz, o que
precisa da Meta, como instalar num computador ou VPS, como usar a interface
simples, como ligar ao Arena IA e o que a API oficial **não** permite.

Projeto base: cópia de `bmachek/social-mcp`, adaptada (não refeita de raiz).

---

## 1. O que ficou a funcionar

### Publicar
| O que quer fazer | Ferramenta MCP |
|---|---|
| Story só no Instagram (foto ou vídeo) | `post_instagram_local_story` |
| Story só na Página Facebook (foto ou vídeo) | `post_facebook_local_story` |
| **Story no Instagram e Facebook ao mesmo tempo** | `post_local_story_dual` |
| Fotografia no feed IG + FB (com ou sem Story) | `post_local_photo_dual` |
| Carrossel IG + FB | `post_local_carousel_dual` |
| Reel IG + FB | `post_local_reel_dual` |

Os ficheiros vêm da pasta de entrada `data/images/`. Depois de publicados com
sucesso são movidos para `data/posted/AAAA-MM-DD/`, para a pasta não crescer sem
controlo e para não serem publicados duas vezes por engano.

### Agendar
| O que quer fazer | Ferramenta MCP |
|---|---|
| Agendar Story IG | `schedule_instagram_local_story` |
| Agendar Story FB | `schedule_facebook_local_story` |
| **Agendar Story IG+FB** | `schedule_local_story_dual` |
| Agendar foto IG+FB | `schedule_local_photo_dual` |
| Ver a fila | `list_scheduled_posts` |
| Ver um agendamento | `get_scheduled_post` |
| Mudar data/hora | `reschedule_scheduled_post` |
| Mudar data/hora e/ou legenda | `edit_scheduled_post` |
| Cancelar | `cancel_scheduled_post` |

Formatos de data/hora aceites (sempre **Europe/Lisbon**):

- `in 2h`, `in 30m`, `in 3d`
- `hoje 19:30` / `today 19:30`
- `amanhã 19:30` / `tomorrow 19:30`
- `2026-12-20 19:30` ou `2026-12-20T19:30`

A fila fica gravada numa base de dados SQLite dentro de `data/scheduler/`,
por isso **sobrevive a reinícios** do servidor, do Docker e do VPS.

### Histórico e anti-duplicados
- Cada publicação é registada em `data/history.jsonl` (data/hora de Lisboa,
  ficheiro, impressão digital SHA-256, plataformas, sucesso/falha).
- `list_history(limit)` mostra o histórico.
- `check_duplicate(filename)` diz se aquele ficheiro já foi publicado e/ou já
  está agendado.
- Tentar publicar o mesmo ficheiro outra vez na mesma plataforma é **recusado**
  (`error: "duplicate"`). Só passa com `force=true`.
- Tentar agendar o mesmo ficheiro duas vezes é recusado (`already_scheduled`).

### Interface web simples (em português)
Corre no mesmo processo do servidor, em `http://<servidor>:3225`.
Permite, com botões:

- ver a pasta de entrada com miniaturas;
- **carregar** fotos e vídeos pelo browser;
- **publicar agora** (Story IG+FB, só IG, só FB, ou foto IG+FB);
- **agendar** com um seletor de data e hora;
- ver a fila, **reagendar** e **cancelar**;
- ver o histórico recente.

Se definir `UI_TOKEN` no `.env`, a interface passa a pedir o token
(`?token=...` no link ou cabeçalho `X-UI-Token`). Para uso na internet, ponha-a
atrás de HTTPS (ver secção 7).

---

## 2. Música da biblioteca do Instagram — resposta honesta

**Não é possível escolher músicas da biblioteca do Instagram/Facebook através
da API oficial da Meta.** Não existe endpoint para isso, e também não existem
endpoints oficiais para adicionar stickers, links, menções, sondagens,
localização ou efeitos de texto numa Story publicada por API.

O que a API oficial permite numa Story: imagem ou vídeo, com o áudio que já
estiver **dentro do ficheiro**, e a duração/limites normais (24 h).

Não inventámos funcionalidades nem usamos endpoints não-oficiais (esses violam
os termos da Meta e arriscam bloquear a conta).

### Alternativas que funcionam
1. **Música dentro do vídeo (recomendada).** Monte o vídeo já com a faixa de
   áudio antes de publicar. Exemplo com ffmpeg (no VPS ou no seu computador):

   ```bash
   ffmpeg -i video.mp4 -i musica.m4a -map 0:v -map 1:a -c:v copy -shortest \
          -c:a aac -b:a 192k story_com_musica.mp4
   ```

   Depois copie `story_com_musica.mp4` para `data/images/` e publique como Story
   de vídeo (IG, FB ou ambas). A música viaja dentro do vídeo.

2. **Publicação assistida.** Publique a Story pela API e, se precisar mesmo de
   um tema da biblioteca da app, recrie essa Story manualmente na aplicação do
   Instagram. A Story criada por API não pode ser editada depois para receber
   música.

> A ferramenta `story_music_info()` devolve esta explicação dentro do próprio
> servidor, para ficar sempre à mão.

---

## 3. Credenciais Meta necessárias

Precisa de **uma vez** (demora ~20-30 min; a Meta pode levar dias a aprovar
permissões avançadas):

1. **Conta Instagram Profissional** (Empresa ou Criador) — não serve conta pessoal.
2. **Página de Facebook** — a conta IG tem de estar ligada a esta Página
   (Instagram → Definições → Conta → Partilhar para outras apps / Página).
3. **App Meta** em <https://developers.facebook.com/apps> (tipo "Empresa"),
   com o produto **Instagram Graph API** (e "Facebook Login for Business").
4. **Token de utilizador de longa duração** (~60 dias) com estas permissões:
   - `instagram_basic`
   - `instagram_content_publish`  → publicar Stories e posts IG
   - `pages_show_list`
   - `pages_read_engagement`
   - `pages_manage_posts`         → publicar na Página e nas Stories FB
   - `business_management`
5. **IDs numéricos**:
   - `IG_USER_ID` — ID da conta IG profissional (não é o @handle).
     `GET /me/accounts?fields=instagram_business_account`
   - `FB_PAGE_ID` — ID da Página. `GET /me/accounts`
   - `META_APP_ID` e `META_APP_SECRET` (opcionais mas recomendados; só servem
     para verificar a validade do token).

> Nota: se a app estiver em modo de desenvolvimento, só publica em contas de
> quem tem um papel na app. Para uso normal, submeta as permissões a App Review.

### Ficheiro `.env` (nunca vai para o GitHub)
Copie o modelo e preencha:

```bash
cp .env.example .env
nano .env
```

```dotenv
META_ACCESS_TOKEN=EAAG...        # token longo, ~60 dias
IG_USER_ID=17841400000000000
FB_PAGE_ID=123456789012345
META_APP_ID=1234567890
META_APP_SECRET=abcdef123456
PUBLIC_BASE_URL=https://social.seudominio.pt
SCHEDULER_TZ=Europe/Lisbon
UI_TOKEN=escolha-uma-frase-longa-e-secreta
```

Regras de segurança já aplicadas no projeto:
- o `.env` está no `.gitignore` — **não é enviado** para o GitHub;
- nenhum token está escrito no código;
- o repositório só tem `.env.example` vazio.

O token expira em ~60 dias. Use `check_token_validity()` para ver quando, e
renove com:

```bash
curl -s "https://graph.facebook.com/v25.0/oauth/access_token?grant_type=fb_exchange_token&client_id=$META_APP_ID&client_secret=$META_APP_SECRET&fb_exchange_token=$META_ACCESS_TOKEN"
```

---

## 4. Instalação passo a passo (VPS ou computador com Docker)

### 4.1 Ter um servidor
VPS mínimo aconselhado: **2 vCPU, 2 GB RAM, 20 GB disco**, Ubuntu 22.04/24.04,
com um domínio (ex.: `social.seudominio.pt`) a apontar para o IP do servidor.
Um domínio é **obrigatório** para o Instagram: a Meta tem de conseguir
descarregar o ficheiro por **HTTPS público**.

### 4.2 Instalar Docker
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-plugin git
sudo usermod -aG docker $USER   # depois saia e volte a entrar
```

### 4.3 Obter o projeto
```bash
git clone <URL-deste-repositorio> social-mcp
cd social-mcp
cp .env.example .env
nano .env     # preencher os valores da secção 3
mkdir -p data/images data/public data/posted data/scheduler
```

### 4.4 Arrancar
```bash
docker compose up -d --build
docker compose logs -f instagram-mcp    # Ctrl+C para sair dos logs
```

Serviços que ficam a correr:

| Serviço | Porta | Para quê |
|---|---|---|
| `instagram-mcp` | 3224 (só 127.0.0.1) | servidor MCP |
| `instagram-mcp` | 3225 (só 127.0.0.1) | interface web |
| `instagram-mcp-files` | 3223 (só 127.0.0.1) | ficheiros temporários que a Meta descarrega |

As portas estão ligadas só a `127.0.0.1` de propósito: nada fica exposto
diretamente à internet. O acesso passa pelo proxy com HTTPS (secção 7).

### 4.4b Atalho sem Docker (para testar depressa)
Se só quer ver a coisa a funcionar hoje, no seu computador, sem instalar Docker:

```bash
cp .env.example .env
nano .env                 # preencher META_ACCESS_TOKEN, IG_USER_ID, FB_PAGE_ID, PUBLIC_BASE_URL
bash arrancar.sh
```

O script cria o ambiente Python, instala as dependências e abre a interface em
`http://localhost:3225`. Diz-lhe logo no início o que falta no `.env`.
(Continua a precisar do `PUBLIC_BASE_URL` em HTTPS para o Instagram — ver 7.1.)

### 4.5 Testar
```bash
curl -s localhost:3225 | head -5        # interface web responde
docker compose exec instagram-mcp python diagnose.py   # valida o token
```

Depois abra `https://social.seudominio.pt/ui/` (ver secção 7) ou use um túnel
SSH: `ssh -L 3225:localhost:3225 utilizador@ip-do-vps`.

### 4.6 Primeira Story
1. Copie `foto.jpg` para `data/images/` (ou carregue na interface web).
2. Na interface: escolha **Story IG+FB** → **Publicar agora**.
3. Confirme no Instagram e no Facebook. Se falhar, a mensagem de erro da Meta
   aparece tal e qual (código, subcódigo, mensagem).

---

## 5. Usar sem interface (só ferramentas MCP)

Exemplos de pedidos ao assistente (Arena IA, Claude, etc.):

- "Lista os ficheiros pendentes em `data/images`."
- "Publica `story_hoje.mp4` como Story no Instagram e no Facebook."
- "Agenda `promo.jpg` para amanhã às 19:30 nas duas plataformas."
- "Mostra a fila de agendamentos."
- "Muda o agendamento `<job_id>` para 24 de dezembro às 10:00."
- "Cancela o agendamento `<job_id>`."
- "Mostra o histórico das últimas 20 publicações."
- "Este ficheiro já foi publicado?"

---

## 6. Requisitos para alojar num VPS

| Item | Recomendação |
|---|---|
| CPU / RAM | 2 vCPU / 2 GB (o vídeo é só enviado, não é processado) |
| Disco | 20 GB; os ficheiros publicados ficam em `data/posted/` |
| Sistema | Ubuntu 22.04/24.04 LTS |
| Rede | IP público, portas 80 e 443 abertas |
| Domínio | obrigatório para IG (URL HTTPS público) |
| Backup | copiar `data/` (histórico + fila) e o `.env` para local seguro |
| Relógio | manter NTP ativo (o agendamento depende da hora certa) |
| Token | renovar a cada ~55 dias; `check_token_validity()` |

O fuso do sistema pode ser UTC — isso não afeta nada. O agendador usa sempre
`Europe/Lisbon` (com mudança de hora automática).

---

## 7. Ligar o MCP ao Arena IA com segurança

O servidor fala **MCP over HTTP** em `http://instagram-mcp:3224/mcp`
(streamable-http). Para o Arena IA (ou qualquer cliente fora do servidor) lhe
chegar, precisa de um endereço **HTTPS público** e de uma palavra-passe.

### 7.1 Proxy com HTTPS (Caddy — mais simples)
```bash
sudo apt install -y caddy
sudo nano /etc/caddy/Caddyfile
```

```caddy
social.seudominio.pt {
    # interface web simples
    handle_path /ui/* {
        reverse_proxy 127.0.0.1:3225
    }
    # servidor MCP, protegido por token
    handle /mcp* {
        @sem_token not header Authorization "Bearer A-TUA-FRASE-SECRETA"
        respond @sem_token 401
        reverse_proxy 127.0.0.1:3224
    }
    # ficheiros temporários que a Meta descarrega
    handle /* {
        reverse_proxy 127.0.0.1:3223
    }
}
```

```bash
sudo systemctl reload caddy
```

Notas:
- Caddy obtém o certificado TLS automaticamente.
- A frase `A-TUA-FRASE-SECRETA` deve ser longa e diferente do `UI_TOKEN`.
- O `PUBLIC_BASE_URL` no `.env` tem de ser `https://social.seudominio.pt`
  (é por aí que a Meta descarrega as imagens das Stories do Instagram).
- `nginx` (ficheiro `nginx/default.conf`) tem de servir `/data/public` a partir
  da raiz; é o que faz o container `instagram-mcp-files`.

### 7.2 Alternativa: rede privada (Tailscale)
Se não quiser expor o MCP à internet:
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```
O servidor passa a ter um IP privado `100.x.y.z`; ligue o Arena IA com o
endereço `http://100.x.y.z:3224/mcp`. A interface web fica em
`http://100.x.y.z:3225`. Nada disto está exposto à internet.

### 7.3 Configurar o cliente MCP
No cliente (Arena IA / Claude Desktop / Claude Code), adicione um servidor MCP
do tipo **HTTP (streamable)**:

```json
{
  "mcpServers": {
    "social-mcp": {
      "type": "http",
      "url": "https://social.seudominio.pt/mcp",
      "headers": { "Authorization": "Bearer A-TUA-FRASE-SECRETA" }
    }
  }
}
```

Se o cliente pedir SSE em vez de streamable-http, mude `MCP_TRANSPORT=sse` no
`.env` e use o caminho `/sse`.

> **Importante:** o servidor MCP não tem autenticação própria. Quem chegar ao
> `/mcp` pode publicar na sua conta. Por isso: HTTPS obrigatório + token no
> proxy + nunca abrir a porta 3224 diretamente na firewall
> (`sudo ufw allow 80,443/tcp` e mais nada).

---

## 8. Limitações reais da API oficial da Meta

| Limitação | Efeito prático |
|---|---|
| Sem escolha de música, stickers, links, menções, sondagens | a música tem de ir dentro do vídeo (secção 2) |
| Stories duram 24 h e não podem ser editadas depois de publicadas | publique bem à primeira; para corrigir, apague na app e republique |
| IG exige URL **HTTPS público** para publicar | domínio + TLS (secção 7) |
| Limite IG: 50 publicações por 24 h | o servidor verifica e recusa acima disso |
| Token de longa duração: ~60 dias | renovar antes de expirar |
| IG usa fluxo em dois passos (criar → esperar → publicar) | fotos até 90 s, vídeos até 600 s de espera |
| Formato de vídeo de Story | MP4/MOV, H.264/AAC, 9:16 recomendado, ≤60 s por segmento |
| App em modo de desenvolvimento | só publica em contas com papel na app; precisa de App Review |
| Sem agendamento nativo da Meta para Stories | o agendamento é feito por este servidor (tem de estar ligado à hora marcada) |

**Consequência importante:** o agendamento corre **no servidor**. Se o VPS
estiver desligado à hora marcada, a publicação não acontece. Ao arrancar, o
servidor recupera a fila e publica os itens em atraso — mas com o atraso
correspondente.

---

## 9. Problemas comuns

| Sintoma | Causa provável | Solução |
|---|---|---|
| `PUBLIC_BASE_URL not configured` | falta no `.env` | preencher e `docker compose up -d` |
| erro `code 190` / `OAuthException` | token expirado | renovar (secção 3) |
| erro `code 10` / `permission` | falta `pages_manage_posts` ou App Review | corrigir permissões |
| IG recusa a imagem | URL não é HTTPS público ou ficheiro >8 MB | verificar domínio e tamanho |
| Story FB não aparece | Página sem permissão de publicar | confirmar papel de admin na Página |
| `already_scheduled` | o ficheiro já está na fila | reagendar o job existente |
| `duplicate` | o conteúdo já foi publicado | usar `force=true` só se for intencional |
| interface web não abre | `UI_ENABLED=false` ou porta fechada | ver `.env` e o proxy |
| hora errada no agendamento | `SCHEDULER_TZ` alterado | repor `Europe/Lisbon` |

Verificações úteis:
```bash
docker compose logs --tail=100 instagram-mcp
docker compose exec instagram-mcp python diagnose.py
curl -s localhost:3225 | head -3
```

---

## 10. Onde ficam os dados

```
data/
├── images/        ← pasta de entrada (fotos e vídeos a publicar)
├── public/        ← ficheiros temporários expostos à Meta (apagados após uso)
├── posted/        ← arquivo por dia, do que já foi publicado
├── scheduler/     ← fila de agendamentos (SQLite, sobrevive a reinícios)
└── history.jsonl  ← histórico + impressões digitais (anti-duplicados)
```

Faça backup de `data/` e do `.env` (guarde o `.env` em local seguro, **nunca**
no GitHub).
