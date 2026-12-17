# Sistema AEE

Aplicação Django para apoiar a equipe de Atendimento Educacional Especializado
(AEE) no cadastro de estudantes, registro de acompanhamentos e revisão de Planos
Educacionais Individualizados (PEIs).

## Acessar a demonstração

O sistema publicado está em:

**[https://suap-aee-k6ms.onrender.com](https://suap-aee-k6ms.onrender.com)**

Faça login com uma conta criada pela administração do sistema. O repositório não
define uma conta ou senha pública para a demonstração. Não insira dados reais ou
informações sigilosas de estudantes nesse ambiente.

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
python -m venv .venv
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

O comando `popular_dados` é idempotente: garante o grupo `equipe_aee` e cria
um estudante de demonstração se ele ainda não existir. Ele **não cria contas de
usuário**.

### 3. Criar uma conta administrativa e iniciar

```bash
python manage.py createsuperuser
python manage.py runserver
```

Abra <http://127.0.0.1:8000/>. A administração do Django fica em
<http://127.0.0.1:8000/admin/>.

## Criar usuários locais de exemplo

Não há usuários ou senhas de demonstração pré-criados. Para evitar credenciais
fixas no código, crie as contas localmente:

1. Entre em `/admin/` com a conta criada por `createsuperuser`.
2. Em **Groups**, crie os grupos `equipe_aee` e `coordenacao_aee`. O primeiro já
   é criado por `popular_dados`; confirme que existe.
3. Em **Users**, crie contas com nomes ilustrativos como:

   | Nome de usuário sugerido | Perfil a configurar |
   | --- | --- |
   | `equipe_demo` | Adicionar ao grupo `equipe_aee` |
   | `coordenacao_demo` | Adicionar ao grupo `coordenacao_aee` |
   | `docente_demo` | Não precisa pertencer aos grupos AEE |

4. Defina uma senha local para cada conta. Não use essas contas ou senhas em
   produção.
5. Para testar o perfil docente, entre como `equipe_demo`, edite um estudante e
   selecione `docente_demo` no campo **Docentes**. O docente verá somente os
   estudantes vinculados a ele.

Ser superusuário não adiciona automaticamente a conta aos grupos AEE. Para
testar as telas da equipe ou da coordenação, associe a conta ao grupo
correspondente.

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
- **Pre-Deploy Command**, quando disponível
  ```bash
  python manage.py migrate
  ```
- **Start Command**
  ```bash
  gunicorn core.wsgi:application --bind 0.0.0.0:$PORT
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
