# Sacolícia Django v2 — fundação experimental

Projeto isolado do Flask. Não apontar para o banco legado. Ainda não está pronto para produção.
 
## Desenvolvimento local (Git Bash)
```sh
cd django_v2
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py makemigrations commerce
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Admin: /admin/. Health: /healthz/.

## Pendências
- Versionar e testar migrações iniciais.
- Validar portal privado, autenticação visual, vitrine, carrinho e gestão própria de estabelecimentos já implementados; implementar histórico e finalização.
- Serviços transacionais de estoque, aprovação, cancelamento e confirmação manual Pix.
- Testes de isolamento entre clientes, concorrência e permissões.
- Importação validada dos dados legados e configuração separada no Render.
- Não publicar nem substituir o banco existente antes da homologação.
