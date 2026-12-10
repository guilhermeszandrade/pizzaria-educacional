# Forno da Vila — Pizzaria Escola

Aplicação didática de gestão e delivery de pizzaria, construída com Flask, MySQL, HTML5, CSS3 e JavaScript puro. O projeto demonstra uma arquitetura organizada por Blueprints, autenticação com sessão, RBAC, transações, consultas parametrizadas e interfaces responsivas.

> **Escopo educacional:** este repositório é uma base funcional de estudo. Pix, cartão e dinheiro são simulações; não existe integração com adquirente, banco ou antifraude. O QR exibido é ilustrativo e não é pagável. Não use dados reais de clientes ou cartões.

## 1. Requisitos

- Python 3.11 ou superior.
- MySQL 8.0.16 ou superior.
- Navegador moderno.
- Acesso à internet no navegador para ViaCEP, Google Fonts e Chart.js via CDN.

## 2. Estrutura do projeto

```text
pizzaria-educacional/
├── app.py                     # ponto de entrada Flask
├── config.py                  # configurações e variáveis de ambiente
├── schema.sql                 # criação do banco e tabelas
├── seed.sql                   # dados fictícios e contas para aula
├── requirements.txt
├── .env.example
├── app/
│   ├── __init__.py            # application factory e registro dos Blueprints
│   ├── db.py                  # pool MySQL, consultas e transações
│   ├── security.py            # decorators login_required / roles_required
│   ├── utils.py               # CPF, normalização e valores monetários
│   ├── auth/routes.py         # login, cadastro e logout
│   ├── public/routes.py       # cardápio, contato, frete e preço de pizza
│   ├── customer/routes.py     # carrinho, cupom, checkout e perfil
│   ├── staff/routes.py        # fila operacional, status e PDV
│   ├── admin/routes.py        # dashboard, produtos e cupons
│   └── services/orders.py     # regras de preço e criação transacional de pedidos
├── templates/                 # templates Jinja2 com HTML semântico
├── static/
│   ├── css/styles.css
│   └── js/                     # Vanilla JS: máscaras, ViaCEP, checkout e gráficos
└── tests/
```

## 3. Instalação local — Windows PowerShell

Abra o terminal na pasta do projeto.

### 3.1. Criar e ativar o ambiente virtual

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação, execute (somente para o usuário atual):

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 3.2. Criar banco e usuário MySQL

Entre no MySQL como administrador:

```sql
CREATE DATABASE pizzaria_escola CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'pizzaria_app'@'localhost' IDENTIFIED BY 'senha_local_forte';
GRANT SELECT, INSERT, UPDATE, DELETE
ON pizzaria_escola.* TO 'pizzaria_app'@'localhost';
FLUSH PRIVILEGES;
```

Saia do cliente MySQL e, na pasta do projeto, importe os scripts. O `schema.sql` também contém `CREATE DATABASE IF NOT EXISTS` e seleciona o banco:

```powershell
cmd /c "mysql -u root -p < schema.sql"
cmd /c "mysql -u root -p pizzaria_escola < seed.sql"
```

> O `schema.sql` é destrutivo para fins de aula: ele remove as tabelas existentes antes de recriá-las. Não execute sobre um banco com dados que deseja preservar.

### 3.3. Configurar variáveis de ambiente

Copie o modelo:

```powershell
Copy-Item .env.example .env
```

Edite `.env` e defina a senha do banco e uma chave secreta forte. Exemplo local:

```dotenv
FLASK_ENV=development
SECRET_KEY=coloque-aqui-uma-chave-aleatoria-longa
SESSION_COOKIE_SECURE=false
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=pizzaria_app
MYSQL_PASSWORD=senha_local_forte
MYSQL_DATABASE=pizzaria_escola
```

Gere uma chave com:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 3.4. Executar

```powershell
python app.py
```

Abra `http://127.0.0.1:5000`.

Para executar os testes unitários de utilitários, com as dependências instaladas:

```powershell
python -m unittest discover -s tests -v
```

No Linux/macOS, a ativação do ambiente virtual é `source .venv/bin/activate`; os comandos MySQL e `python app.py` são equivalentes.

## 4. Contas fictícias para testes

As duas contas internas usam a senha de sala de aula `Pizza@123`.

| Perfil | E-mail | Senha |
|---|---|---|
| Administrador | `admin@pizzaria.local` | `Pizza@123` |
| Funcionário | `funcionario@pizzaria.local` | `Pizza@123` |

O cliente deve ser criado pela tela de cadastro. Os CPFs, telefones, nomes, endereços, produtos, preços e cupons do seed são fictícios para teste; substitua-os antes de qualquer demonstração pública.

## 5. Fluxos para testar

1. Entre como cliente e navegue pelo cardápio.
2. Personalize uma pizza com tamanho, borda e um ou dois sabores. O preço meio a meio é o maior preço entre os sabores, mais o adicional da borda.
3. Adicione bebida ou sobremesa e abra o carrinho.
4. No checkout, escolha retirada ou entrega. Para testar o frete, use um dos bairros cadastrados no `seed.sql` e um CEP válido do ViaCEP.
5. Aplique `BEMVINDO10` ou `PIZZA5` em um pedido que atinja o valor mínimo.
6. Finalize com Pix, cartão ou dinheiro. O pedido será criado com `payment_status = 'DEMO'`.
7. Entre como funcionário e atualize a fila operacional; registre vendas presenciais no PDV.
8. Entre como administrador, pause/ative produtos, edite preços, cadastre cupons e filtre o dashboard por período.

## 6. Regras de negócio principais

- Cadastro público sempre atribui o perfil `CLIENT`; o cliente não consegue escolher `STAFF` ou `ADMIN` no formulário.
- Acesso administrativo e operacional é conferido no servidor por decorators RBAC.
- Senhas novas são armazenadas com `werkzeug.security.generate_password_hash`; o seed usa hash PBKDF2-SHA256 de demonstração.
- CPF é validado no navegador e no servidor; o banco também impõe unicidade para CPF e e-mail.
- O carrinho da sessão armazena IDs e quantidades, não preços confiáveis. O serviço recalcula preços consultando o MySQL.
- Cupom, frete, subtotal, desconto e total são recalculados no servidor no momento do checkout.
- A criação de pedido, itens, histórico inicial e resgate do cupom acontece em uma transação SQL.
- O histórico de status registra usuário, estado e horário.
- O funcionário só pode executar transições definidas no mapa `ALLOWED_TRANSITIONS`.
- `order_source` distingue `SITE` de `POS`; o pedido de PDV registra o ID do funcionário.
- Consultas dinâmicas usam placeholders `%s` e parâmetros separados. Não concatene valores de formulário em SQL.

## 7. Rotas para explorar em aula

| Área | Rota | Responsabilidade |
|---|---|---|
| Pública | `/cardapio` | Categorias, pesquisa e personalização |
| Pública | `/sobre` | Conteúdo institucional e contato |
| Autenticação | `/auth/entrar` | Login e sessão |
| Autenticação | `/auth/cadastro` | Cadastro público como CLIENT |
| Cliente | `/carrinho` | Resumo do carrinho |
| Cliente | `/checkout` | Frete, cupom, pagamento demonstrativo e pedido |
| Cliente | `/perfil` | Dados, endereços e pedidos anteriores |
| Equipe | `/operacao` | Fila operacional e atualização de status |
| Equipe | `/operacao/pdv` | Venda presencial/telefone |
| Admin | `/admin` | Indicadores e comparativos |
| Admin | `/admin/produtos` | Cadastro, edição e disponibilidade |
| Admin | `/admin/cupons` | Cupons e limites de uso |

### APIs usadas pelo JavaScript

- `GET /api/carrinho`
- `POST /api/carrinho/adicionar`
- `POST /api/carrinho/remover`
- `GET /api/precos-pizza`
- `GET /api/frete`
- `POST /api/cupons/validar`
- `GET /operacao/api/fila`
- `GET /admin/api/analytics`

As APIs mutáveis recebem CSRF token no cabeçalho `X-CSRFToken`.

## 8. Sequência didática sugerida

| Aula | Tema | Resultado esperado |
|---|---|---|
| 1 | Requisitos, UX e modelo relacional | Fluxos e DER das entidades principais |
| 2 | Ambiente, Flask Factory e Blueprints | Aplicação inicial e rotas separadas |
| 3 | MySQL, CRUD e SQL parametrizado | Catálogo persistido com seed |
| 4 | Sessões, hash e RBAC | Login, cadastro e áreas protegidas |
| 5 | Carrinho, preços e checkout | Regras de pizza, cupom, frete e transação |
| 6 | Operação e PDV | Fila, histórico de status e origem da venda |
| 7 | Dashboard, acessibilidade e QA | Gráficos, testes e revisão de segurança |

## 9. Segurança: o que o projeto demonstra e o que falta para produção

**Incluído nesta base:** hash de senha, RBAC no backend, validações essenciais, CSRF, cookies HTTPOnly/SameSite, consultas parametrizadas, transações, limites de quantidade e recalculação de preço no servidor.

**Antes de produção, implemente e revise:** HTTPS obrigatório (`SESSION_COOKIE_SECURE=true`), gestão de segredos fora do repositório, rate limiting de login/cadastro, verificação de e-mail e recuperação segura de senha, logs/auditoria, backups e restauração testada, política de retenção e LGPD, cabeçalhos CSP/HSTS, monitoramento, testes automatizados e revisão de permissões MySQL.

Para pagamento real, use um provedor PCI-compliant e tokenização/checkout hospedado. Nunca receba nem armazene PAN completo, CVV ou senha de cartão no seu servidor. O formulário desta demonstração não envia os campos do cartão ao Flask.

## 10. Limitações intencionais do MVP

- A fila atualiza por polling a cada 15 segundos. Para atualizações instantâneas, evolua para Server-Sent Events ou WebSockets com autenticação.
- O QR Pix é uma ilustração, não um payload EMV válido.
- A simulação de cartão usa validação local (Luhn/validade), sem autorização bancária.
- O seed contém bairros e taxas de exemplo. A taxa depende do par bairro/cidade retornado pelo ViaCEP.
- A imagem dos produtos usa ilustrações/emoji; adicione imagens otimizadas e um fluxo de upload validado para uma versão visual final.
- Não há controle de estoque, emissão fiscal, cálculo tributário, integração logística ou cancelamento financeiro real.
