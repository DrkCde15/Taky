<p align="center">
  <img src="frontend/public/logo.png" alt="Taky logo" width="80" height="80">
</p>

# Taky - Sistema de Gerenciamento de Tarefas

Taky é um aplicativo de gerenciamento de tarefas com quadro Kanban drag-and-drop, visão em calendário, gerenciamento de equipes, analytics para administradores, notificações em tempo real e suporte a comentários, anexos e registro de horas.

**Stack:** FastAPI (Python) + React 19 (TanStack Start) + SQLite

**Rotas:** `/` redireciona para `/login` (sem sessão) ou `/tarefas` (com sessão). Públicas: `/login`, `/register`, `/forgot-password`, `/reset-password`. Internas: `/tarefas`, `/calendar`, `/teams`, `/profile`, `/admin`.

---

## Funcionalidades

### Quadro Kanban
- Arraste tarefas entre colunas (A Fazer, Em Andamento, Bloqueado, Concluído) via `@dnd-kit`
- Busca por título/descrição/tags e filtro por membro ou "Minhas tarefas"
- Níveis de prioridade (Baixa/Média/Alta) com cores distintas e tags personalizadas
- Modal de edição com abas: detalhes (com editor markdown), comentários, histórico de alterações e anexos
- Criação rápida de tarefas diretamente do navbar

### Calendário
- Visualização de prazos no calendário mensal
- Dias com tarefas destacados por prioridade (alta em vermelho)
- Lista de tarefas ao selecionar um dia

### Analytics (Admin)
- Dashboard com KPIs: total de tarefas, horas gastas, tarefas bloqueadas
- Gráficos de pizza (distribuição por status) e barras (tarefas por membro) via Recharts
- Filtro por período e visão por membro da equipe

### Gerenciamento de Equipes
- Cadastro com seleção de perfil — Admin ou Membro
- Primeiro usuário sempre é admin; apenas um admin por sistema
- Membros sem equipe veem um modal de seleção ao entrar; admins criam a primeira equipe
- Admins podem gerar links de convite de uso único, válidos por 7 dias, para o cadastro de novos usuários
- Usuários podem pertencer a múltiplas equipes via tabela associativa `TeamMember`
- Gerenciamento de membros com remoção e transferência de tarefas

### Notificações
- Notificações automáticas ao ser atribuído a uma tarefa, ao ter status alterado ou ao receber comentário
- Sino no navbar com contador de não lidas
- Dropdown com lista de notificações e ação de marcar como lida
- Entrega em tempo real via WebSocket (com fallback de polling a cada 5 min)

### Comentários e Histórico
- Comentários com suporte a markdown em cada tarefa
- Histórico detalhado de todas as alterações (status, prioridade, criação)
- Linha do tempo com usuário, ação e timestamp

### Anexos
- Upload/download de arquivos: `.pdf`, `.csv`, `.xlsx`, `.docx`, `.json`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.txt`, `.zip`
- Validação de tamanho (máx. 10MB) e extensão
- Nomes sanitizados e armazenamento seguro no servidor

### Registro de Horas
- Apontamento de horas gastas por tarefa
- Histórico de time logs com descrição

### Subtarefas
- Suporte a tarefas pai/filho (auto-relacionamento no modelo `Task`)
- Estrutura hierárquica para decomposição de tarefas complexas

### Tempo Real
- WebSocket por projeto para atualizações ao vivo
- Eventos: `TASK_CREATED`, `TASK_UPDATED`
- Reconexão automática com backoff exponencial

---

## Tecnologias

### Frontend
| Categoria | Tecnologia |
|-----------|-----------|
| Framework | React 19, TanStack Start (file-based routing + SSR) |
| Linguagem | TypeScript |
| Build | Vite 8, Nitro (Cloudflare) |
| Estado | Zustand 5 (auth + tasks), TanStack Query (server state) |
| Estilos | Tailwind CSS 4 + shadcn/ui (New York) + glassmorphism |
| Ícones | Lucide |
| Drag-and-drop | @dnd-kit |
| Gráficos | Recharts |
| Calendário | react-calendar |
| Editor | @uiw/react-md-editor |
| Formulários | react-hook-form + zod |
| Toast | Sonner |
| HTTP | Axios (com refresh automático de token) |
| WebSocket | Cliente próprio com reconexão |

### Backend
| Categoria | Tecnologia |
|-----------|-----------|
| Framework | FastAPI (Python) |
| ORM | SQLAlchemy 2.0 |
| Banco | SQLite (sqlite3) |
| Autenticação | JWT (python-jose) com access + refresh tokens |
| Senhas | passlib (pbkdf2_sha256) |
| Validação | Pydantic v2 |
| WebSocket | Starlette WebSocket nativo |
| Upload | Validação de tipo/tamanho + sanitização |
| CORS | Configurável via `ALLOWED_ORIGINS` |

---

## API - Visão Geral

### Autenticação

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| POST | `/auth/register` | — | Cadastrar usuário (role: admin/member). Primeiro user vira admin |
| POST | `/auth/token` | — (form) | Login (username=email, password). Retorna JWT + refresh + user |
| POST | `/auth/refresh` | cookie HttpOnly | Renovar access token (aceita token no body por compatibilidade) |
| POST | `/auth/logout` | cookie HttpOnly | Encerrar sessão e remover o cookie de refresh |
| GET | `/auth/me` | `Bearer` | Perfil do usuário logado (com `team_memberships`) |
| PUT | `/auth/me` | `Bearer` | Atualizar nome/email/avatar |
| POST | `/auth/invite` | `Admin` | Criar token de convite (válido por 7 dias) |
| POST | `/auth/invite/validate` | — | Validar token de convite |

### Equipes

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| GET | `/teams` | — | Listar todas as equipes |
| POST | `/teams` | `Bearer` (admin) | Criar equipe. Criador vira admin da equipe |
| POST | `/teams/{id}/join` | `Bearer` | Entrar em uma equipe como member |

### Projetos

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| GET | `/projects/team/{team_id}` | `Bearer` | Listar projetos de uma equipe |
| POST | `/projects` | `Bearer` | Criar projeto em uma equipe |

### Tarefas

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| GET | `/tasks?project_id=` | — | Listar tarefas de um projeto (inclui comentários, arquivos, histórico, time logs, subtarefas) |
| POST | `/tasks` | `Bearer` | Criar tarefa |
| PUT | `/tasks/{id}` | `Bearer` | Atualizar tarefa (status, prioridade, assignee, etc.) |
| DELETE | `/tasks/{id}` | `Admin` | Excluir tarefa |
| POST | `/tasks/{id}/comments` | `Bearer` | Adicionar comentário |
| POST | `/tasks/{id}/files` | `Bearer` | Upload de arquivo (multipart) |
| GET | `/tasks/files/{file_id}` | `Bearer` | Download de arquivo |
| POST | `/tasks/{id}/timelogs` | `Bearer` | Registrar horas na tarefa |
| GET | `/tasks/{id}/timelogs` | `Bearer` | Listar registros de horas |

### Membros

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| GET | `/members` | — | Listar todos os usuários |
| DELETE | `/members/{id}` | `Admin` | Remover membro (reassinala tarefas para null, apaga comentários/histórico) |

### Notificações

| Método | Rota | Autenticação | Descrição |
|--------|------|-------------|-----------|
| GET | `/notifications` | `Bearer` | Listar notificações do usuário |
| GET | `/notifications/unread-count` | `Bearer` | Contagem de não lidas |
| PATCH | `/notifications/{id}/read` | `Bearer` | Marcar como lida |
| POST | `/notifications/read-all` | `Bearer` | Marcar todas como lidas |

### WebSocket

| Conexão | Descrição |
|---------|-----------|
| `ws://localhost:8000/ws/projects/{project_id}` | Receber atualizações ao vivo do projeto (TASK_CREATED, TASK_UPDATED) |

---

## Permissões

| Papel | Acesso |
|-------|--------|
| **Admin (sistema)** | Criar equipes, gerenciar membros (remover), ver analytics, excluir qualquer tarefa, criar invites |
| **Membro** | Visualizar e gerenciar tarefas atribuídas, adicionar comentários, enviar arquivos, registrar horas |
| **Team Admin** | (via `TeamMember.role`) Controle adicional dentro da equipe |
| **Sem equipe** | Modal de onboarding: admin cria equipe, member seleciona uma para entrar |

---

## Como Começar

### 1. Backend

```bash
cd backend
python -m venv venv
.\venv\Scripts\activate

pip install -r requirements.txt

# Configure o .env (copie de .env.example):
# DATABASE_URL=sqlite:///./taky.db
# SECRET_KEY=sua_chave_secreta
# ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8000

uvicorn main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

O frontend roda em `http://localhost:5173` e faz requisições para o backend em `http://localhost:8000`.

### 3. Build de Produção (Frontend)

```bash
cd frontend
npm run build
npm run preview
```

---

### Variáveis de ambiente de build

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `VITE_BASE_PATH` | — | Base path para o roteador TanStack Router (ex: `/repo/`) |
| `VITE_API_URL` | — (mesma origem) | URL do backend. URLs com `localhost` são ignoradas em builds de produção |

> No Render não é preciso definir nenhuma dessas variáveis: o build usa a mesma origem da API.

### Deploy em produção (Render)

O deploy canônico é no **Render**: `backend/build.sh` instala o Node, gera `frontend/dist` e o FastAPI serve os arquivos estáticos junto com a API (catch-all em `main.py`). Assim, frontend e API compartilham a mesma origem e não é preciso configurar `VITE_API_URL`.

Start Command do Web Service:

```bash
alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port $PORT
```

Variáveis obrigatórias no serviço do Render:

```dotenv
DATABASE_URL=postgresql://...
SECRET_KEY=chave_longa_e_aleatoria
ALLOWED_ORIGINS=https://seu-servico.onrender.com
FRONTEND_URL=https://seu-servico.onrender.com
COOKIE_SECURE=true
```

> `RENDER` é definida pelo Render. Se `SECRET_KEY` ficar com o valor padrão, o serviço falha na inicialização de propósito.
> O link de convite usa `FRONTEND_URL`; se ela estiver no padrão local durante uma requisição de produção, usa a origem da própria requisição.

### Proteções de autenticação

Os endpoints de autenticação limitam tentativas por janela: `/auth/token` permite 10 por minuto por IP e conta, `/auth/refresh` 30 por minuto por IP, e `/auth/forgot-password` 5 por hora por IP e e-mail. Exceder o limite retorna `429` com `Retry-After`; os contadores ficam no banco da aplicação.

O WebSocket `/ws/projects/{project_id}` exige um token de acesso no primeiro frame JSON (`{"token":"..."}`) e valida a participação do usuário na equipe do projeto. O token não deve ser enviado na URL.

O workflow `.github/workflows/deploy.yml` aciona o deploy hook do Render a cada push em `main` e também pode ser iniciado manualmente em **Actions → Deploy to Render → Run workflow**. Configure o segredo `RENDER_DEPLOY_HOOK_URL` nas configurações do repositório em **Settings → Secrets and variables → Actions**. Não há landing pública nem espelho em GitHub Pages.

### Roteamento SPA

O FastAPI serve o SPA gerado em `frontend/dist` e tem um catch-all em `main.py`: qualquer caminho que não seja arquivo nem rota de API devolve `index.html` com status 200. Assim, links diretos como `/tarefas` ou `/calendar` funcionam.

```
frontend/dist/
├── index.html            # App shell (entrada do SPA)
├── 404.html              # Cópia gerada pelo postbuild (redundante no Render)
├── assets/               # JS/CSS compilados
└── ...
```

A rota `/` redireciona no cliente para `/login` (sem sessão) ou `/tarefas` (com sessão).

### Operação e rollback

- **Health check**: `GET /health` no Web Service (200 quando API + banco respondem, 503 caso contrário).
- **Logs**: o app emite uma linha JSON por requisição com `request_id`, `method`, `path`, `status` e `duration_ms`, e devolve o header `X-Request-ID`. Use esse id para correlacionar com os logs do Render.
- **Migrations**: `alembic upgrade head` roda no start (`Procfile`). Para criar uma nova migration após alterar um modelo: `cd backend && alembic revision --autogenerate -m "descricao"`.
- **Rollback do banco (Neon)**: o plano tem PITR de 6 h. No console da Neon, abra o projeto `taky` → *Branches* → *Restore* → escolha o timestamp anterior ao problema e restaure para um **novo branch**. Teste, depois troque `DATABASE_URL` no Render para a URL do novo branch e faça redeploy. Evite restaurar sobre a branch `main` sem backup.
- **Rollback de código**: no Render, *Deployments* → selecione um deploy anterior → *Redeploy*.

---

## Variáveis de Ambiente (.env)

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `MYSQL_HOST` | `localhost` | Host do MySQL |
| `MYSQL_PORT` | `3306` | Porta do MySQL |
| `MYSQL_USER` | `root` | Usuário MySQL |
| `MYSQL_PASSWORD` | — | Senha MySQL |
| `MYSQL_DATABASE` | `taky_db` | Nome do banco |
| `SECRET_KEY` | `change_me_in_production` | Chave para assinar JWT |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Origens permitidas no CORS (separadas por vírgula) |
| `FRONTEND_URL` | `http://localhost:5173` | Base para links de convite e e-mails |
| `COOKIE_SECURE` | `false` | Envia o cookie de refresh apenas por HTTPS (use `true` em produção) |

> A senha deve ter no mínimo 8 caracteres, com ao menos 1 maiúscula, 1 minúscula, 1 número e 1 caractere especial.

---

## Estrutura do Projeto

```
Taky/
├── backend/
│   ├── core/          # Config, database, security, websocket
│   ├── models/        # SQLAlchemy models (User, Team, Task, etc.)
│   ├── routers/       # FastAPI route handlers (auth, teams, tasks, etc.)
│   ├── schemas/       # Pydantic schemas (request/response validation)
│   ├── services/      # Business logic layer
│   ├── utils/         # Validators (password, filename)
│   ├── uploads/       # File storage directory
│   └── main.py        # FastAPI app entry point
│
└── frontend/
    └── src/
        ├── routes/          # TanStack file-based routing
        ├── components/      # React components (Kanban, Modals, Navbar)
        │   ├── kanban/      # Column, TaskCard, ModalEditTask
        │   └── ui/          # shadcn/ui primitives
        ├── stores/          # Zustand stores (auth, tasks, notifications)
        ├── lib/             # Websocket, utilities, error handling
        └── utils/           # Axios API client
```
