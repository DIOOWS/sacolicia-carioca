# Sacolícia Django v2 — homologação

Projeto isolado do Flask. Não apontar para o banco legado. O fluxo PIX exige verificação manual pela gestão e um link HTTPS válido por pedido.

## Desenvolvimento local (Git Bash)
```sh
cd django_v2
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py migrate
python manage.py createsuperuser
python manage.py test commerce
python manage.py runserver
```

A área do cliente tem login exclusivo em /cliente/entrar/. A gestão tem login exclusivo em /gestao/entrar/ e cadastros em /admin/. O cliente não pode acessar as rotas administrativas e a gestão não pode usar o carrinho do cliente. Crie usuário normal no Django Admin e vincule a um Customer ativo. O cliente inicia na vitrine / e cadastra os estabelecimentos em /profile/. O controle de estoque está suspenso: o catálogo usa a situação Ativo do produto, os pedidos não reservam nem dão baixa no estoque. Os valores antigos permanecem no banco. O SKU é gerado automaticamente e as categorias são cadastradas no Django Admin. A gestão insere o link de cobrança Pix correspondente ao valor, verifica o recebimento no banco e conclui o pedido.

## Render
Criar serviço separado, branch django-v2, Root Directory django_v2.
Build: pip install -r requirements.txt && python manage.py collectstatic --noinput
Start: sh deploy-start.sh
Health: /healthz/

Ambiente:
- DJANGO_SECRET_KEY: segredo forte, nunca no GitHub.
- DJANGO_V2_DATABASE_URL: PostgreSQL seguro (com SSL), no projeto Supabase reservado para Sacolícia. Usar a conexão direta (IPv6 disponível) ou Session pooler, não Transaction pooler. O Django configura o search_path exclusivamente para o schema privado sacolicia em cada conexão. Não usar o banco do Facility. O schema deve existir e o usuário de conexão deve ter USAGE e CREATE nele; não expor sacolicia pela Data API.
- DJANGO_ALLOWED_HOSTS: hostname do serviço
- DJANGO_CSRF_TRUSTED_ORIGINS: origem https do serviço, se necessário.
- DJANGO_DEBUG: não habilitar em produção.

Executar testes com PostgreSQL antes de migrar clientes reais; proteger as tabelas Django contra acesso pela Data API do Supabase (manter o schema sacolicia fora dos schemas expostos).
Criar superusuário por mecanismo seguro, não com senha no código. Não há migração automática de usuários ou pedidos do Flask.

Fotos: configure CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY e CLOUDINARY_API_SECRET no Render. O cadastro de Produtos aceita upload JPG/PNG/WebP (até 5 MB), armazena a imagem no Cloudinary e grava apenas a URL HTTPS. Não use armazenamento local efêmero para fotos.
