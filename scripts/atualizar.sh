#!/usr/bin/env bash
# Atualiza o sistema na VPS: backup → código novo → rebuild → sobe.
# Uso (na pasta do projeto): ./scripts/atualizar.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "1/4 Backup antes de atualizar…"
./scripts/backup.sh

echo "2/4 Baixando o código novo…"
git pull --ff-only

echo "3/4 Reconstruindo e subindo (as migrations rodam sozinhas no start)…"
docker compose up -d --build

echo "4/4 Conferindo a saúde do app…"
no_ar=""
for _ in $(seq 1 30); do
  if docker compose exec -T app python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" 2>/dev/null; then
    no_ar=1
    break
  fi
  sleep 3
done
if [ -z "$no_ar" ]; then
  echo "O app não respondeu. Veja os logs: docker compose logs --tail=100 app" >&2
  exit 1
fi

# Responder não basta: o app e o endereço público precisam estar com o código baixado agora.
versao_em() {
  docker compose exec -T app python -c "import json,sys,urllib.request; print(json.load(urllib.request.urlopen(sys.argv[1], timeout=10)).get('versao_gerador') or 'antiga')" "$1" 2>/dev/null
}
esperada="$(sed -n 's/^VERSAO_GERADOR = "\(.*\)"$/\1/p' backend/app/core/versao.py)"
echo "Código baixado: $(git log -1 --format='%h %ci %s')"
echo "Versão do gerador de relatórios: $esperada"

no_app="$(versao_em http://127.0.0.1:8000/api/health)" || no_app=""
if [ "$no_app" != "$esperada" ]; then
  echo "ERRO: o app subiu com a versão '${no_app:-desconhecida}', e não '$esperada'. A imagem não foi reconstruída." >&2
  exit 1
fi

dominio="$(sed -n 's/^DOMAIN=//p' .env 2>/dev/null | tail -n 1 | tr -d "\"' \r")"
if [ -z "$dominio" ]; then
  echo "AVISO: sem DOMAIN no .env. Abra https://SEU_DOMINIO/api/health e confira se aparece \"versao_gerador\":\"$esperada\"."
elif ! publica="$(versao_em "https://$dominio/api/health")"; then
  echo "AVISO: não consegui consultar https://$dominio daqui. Abra https://$dominio/api/health e confira se aparece \"versao_gerador\":\"$esperada\"."
elif [ "$publica" != "$esperada" ]; then
  echo "ERRO: https://$dominio ainda entrega a versão '$publica', e não '$esperada'." >&2
  echo "O endereço público é servido por outro container (outra pasta, ou uma stack do Portainer)." >&2
  echo "Containers em execução:" >&2
  docker ps --format '  {{.Names}} | {{.Image}} | {{.Ports}}' >&2
  exit 1
fi

echo "Pronto: sistema atualizado e respondendo."
