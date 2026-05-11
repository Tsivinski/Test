#!/bin/bash
# scripts/create_structure.sh

echo "=== Создание структуры проекта ==="

# Backend структура
mkdir -p src/api/v1/{auth,documents,users,companies,settings,analytics,ml,admin}
mkdir -p src/api/middleware
mkdir -p src/api/dependencies
mkdir -p src/db/{session,models}
mkdir -p src/services/{auth,documents,ml,analytics}
mkdir -p src/ml/{vision,extraction,authenticity,ensemble,ocr,explainability}
mkdir -p src/utils/{cache,storage,validators,security}
mkdir -p src/bot/{handlers,ui,services,utils}

# Frontend структура
mkdir -p frontend/src/{components,pages,services,store,hooks,utils,types}
mkdir -p frontend/src/components/{common,layout,forms,charts,documents}
mkdir -p frontend/src/pages/{auth,dashboard,documents,settings,analytics,admin}
mkdir -p frontend/src/services/{api,auth,websocket,export}
mkdir -p frontend/src/store/{auth,documents,settings,ui}

# Storage структура
mkdir -p storage/{documents,models,temp,cache,exports,quarantine,images,heatmaps}
mkdir -p storage/documents/{original,processed,thumbnails}
mkdir -p storage/models/{vision_ai,extraction,authenticity,ensemble}

# Configs
mkdir -p configs/{alembic,prometheus,grafana,nginx}

# Создать .gitkeep файлы
find storage -type d -exec touch {}/.gitkeep \;

echo "✅ Структура создана"
