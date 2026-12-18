# Sistema AEE

Aplicação Django para apoiar a equipe de Atendimento Educacional Especializado
(AEE) no cadastro de estudantes, registro de acompanhamentos e revisão de Planos
Educacionais Individualizados (PEIs).

## Acessar a demonstração

O sistema publicado está em:

**[https://suap-aee-k6ms.onrender.com](https://suap-aee-k6ms.onrender.com)**

Contas públicas de demonstração (use a mesma senha para todas):

| Perfil | Usuário | Senha |
| --- | --- | --- |
| Administração / Django Admin | `admin_demo` | `AeeDemo2026!` |
| Equipe AEE | `equipe_demo` | `AeeDemo2026!` |
| Coordenação AEE | `coordenacao_demo` | `AeeDemo2026!` |
| Docente | `docente_demo` | `AeeDemo2026!` |

Essas credenciais são intencionalmente públicas e exclusivas para avaliação,
com dados fictícios. O comando `popular_dados` precisa ser executado no banco
usado pelo serviço para que as contas existam. Não use essas credenciais nem
esse banco em produção e não insira informações reais de estudantes.

## O que é possível fazer

- **Equipe AEE:** cadastrar, pesquisar, editar e inativar estudantes; registrar
  acompanhamentos; criar e editar rascunhos de PEI; enviar PEIs para análise.
- **Coordenação AEE:** consultar o painel e aprovar ou devolver PEIs enviados
  para análise. A devolução exige justificativa.
- **Docentes:** consultar orientações pedagógicas dos estudantes vinculados,
  sem acesso às observações sigilosas.
- **PEIs:** consultar o histórico de revisão. Um PEI aprovado não pode ser
  editado; a equipe pode iniciar uma nova versão preservando o plano aprovado.

## Requisitos para desenvolvimento local

- Python compatível com a versão Django declarada em `requirements.txt`
  (o ambiente de desenvolvimento atual usa Python 3.14).
- Git.

### 1. Obter o projeto e criar o ambiente Python

```bash
git clone https://github.com/IsaacLira42/Suap_AEE.git
cd Suap_AEE
python3 -m venv .venv
```

Ative o ambiente virtual:

```bash
# Linux/macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

### 2. Instalar dependências e preparar o banco

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py popular_dados
```

O comando `popular_dados` é idempotente e prepara dados fictícios para
desenvolvimento: 10 estudantes, 20 acompanhamentos, 10 PEIs em diferentes
situações e os grupos `equipe_aee` e `coordenacao_aee`. Também cria as contas
`admin_demo`, `equipe_demo`, `coordenacao_demo` e `docente_demo`, vinculando o
docente a cinco estudantes. Todas usam a senha pública `AeeDemo2026!`; o
comando redefine essas senhas em cada execução. `admin_demo` é superusuário.

Esse seed e essas credenciais são somente para demonstração e teste técnico.
Não execute o comando em um banco com dados reais ou de produção.

### 3. Criar uma conta administrativa e iniciar

```bash
python manage.py runserver
```

Abra <http://127.0.0.1:8000/>. A administração do Django fica em
<http://127.0.0.1:8000/admin/>; entre com `admin_demo` e `AeeDemo2026!`.

## Criar usuários locais de exemplo

O comando `popular_dados` cria os quatro usuários de demonstração listados
acima. Entre em `/admin/` com `admin_demo`. Os modelos **Estudante**,
**Acompanhamento**, **PEI** e **Histórico PEI** usam o Admin padrão do Django:
podem ser criados, editados e excluídos. Para preservar o fluxo de revisão e o
histórico dos PEIs, prefira fazer essas operações pelas telas da aplicação.

Para testar cada perfil da aplicação, entre com `equipe_demo`,
`coordenacao_demo` ou `docente_demo`, usando a senha `AeeDemo2026!`.

## Caminhos principais

| Tela | URL local | Acesso |
| --- | --- | --- |
| Entrar | `/entrar/` | Usuários cadastrados |
| Painel da equipe | `/painel/` | `equipe_aee` e `coordenacao_aee` |
| Estudantes | `/estudantes/` | `equipe_aee` |
| PEIs | `/peis/` | `equipe_aee` e `coordenacao_aee` |
| Meus estudantes | `/meus-estudantes/` | Usuários docentes vinculados |

## Testes e arquivos estáticos

Execute os testes automatizados com:

```bash
python manage.py test aee
```

Para coletar os arquivos estáticos em uma build:

```bash
python manage.py collectstatic --no-input
```

## Deploy no Render

O endereço publicado é
[suap-aee-k6ms.onrender.com](https://suap-aee-k6ms.onrender.com).
Uma configuração típica do serviço web é:

- **Build Command**
  ```bash
  pip install -r requirements.txt && python manage.py collectstatic --no-input
  ```
- **Start Command** (para a demonstração de avaliação)
  ```bash
  python manage.py migrate && python manage.py popular_dados && gunicorn core.wsgi:application --bind 0.0.0.0:$PORT
  ```

Antes de usar o serviço com dados de produção, revise as configurações em
`core/settings.py`. No estado atual, elas ainda usam `DEBUG = True`, uma chave
secreta definida no arquivo e SQLite. Configure uma chave secreta fora do
código, desative o debug, defina os hosts e origens CSRF do serviço e prefira
um banco persistente, como o PostgreSQL gerenciado pelo Render. `collectstatic`
coleta os arquivos, mas o projeto também precisa de uma estratégia de serving
de arquivos estáticos em produção (por exemplo, WhiteNoise ou um serviço
estático).

Não use o ambiente de demonstração para armazenar informações pessoais ou
sigilosas de estudantes.
