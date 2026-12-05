#!/usr/bin/env bash
# Показывает, чем ядро в этом репозитории отличается от kassa-track1.
# Копирование сознательное: трек 2 должен собираться без второго репозитория.
set -euo pipefail
SRC="${1:-../kassa-track1}"
if [[ ! -d "$SRC" ]]; then
  echo "не найден $SRC — укажите путь к kassa-track1: ./scripts/sync_core.sh /path/to/kassa-track1"
  exit 1
fi
echo "== различия ядра =="
diff -ru --label "track1" --label "track2" "$SRC/src/agent/logic.py" src/core/logic.py || true
diff -ru --label "track1" --label "track2" "$SRC/src/mcp_client/client.py" src/core/client.py || true
diff -ru --label "track1" --label "track2" "$SRC/src/agent/pipeline.py" src/core/pipeline.py || true
echo
echo "Перенос вручную: правки ядра сначала делаем в kassa-track1, потом копируем сюда."
