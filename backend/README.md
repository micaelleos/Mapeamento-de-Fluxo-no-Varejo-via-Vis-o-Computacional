# Backend

Assina as mensagens das lojas no MQTT e faz projeção homográfica, fusão multicâmera, rastreamento e
análises. Guarda o histórico no Firestore e serve a API usada pelo frontend.

- Contrato MQTT: [`contracts/mqtt.md`](../specs/001-backend-ingestao-loja/contracts/mqtt.md)
- API HTTP: [`contracts/api.md`](../specs/001-backend-ingestao-loja/contracts/api.md)
- Dados: [`data-model.md`](../specs/001-backend-ingestao-loja/data-model.md)

| Rota | O que faz |
|---|---|
| `GET /health` | sem autenticação |
| `GET /api/lojas/{loja}/ao-vivo` | pessoas na planta agora + rastros de 10 s |
| `GET /api/lojas/{loja}/status` | online/offline, estado e métricas do servidor da loja |
| `GET /api/lojas/{loja}/analise?minutos=15\|60\|360\|1440` | KPIs, zonas, ocupação e mapa de calor |
| `POST /api/lojas/{loja}/simulacao` | `{"ligada": bool}`: pausa ou retoma a loja |
| `POST /api/lojas/{loja}/cameras/{cam_id}/calibracao` | upload do JSON de calibração |

## Configurações

- `configs/backend_local.yaml`: armazenamento em memória, sem autenticação, MQTT local.
- `configs/backend_nuvem.yaml`: Firestore, Firebase Auth e EMQX. As variáveis de ambiente são:
  - broker: `MQTT_HOST`, `MQTT_PORTA`, `MQTT_USUARIO_BACKEND`, `MQTT_SENHA_BACKEND`;
  - Firebase: `FIREBASE_PROJETO` e, fora da GCP, `GOOGLE_APPLICATION_CREDENTIALS`;
  - frontend: `CORS_ORIGENS`, com a URL do Firebase Hosting.

`auth.modo: desligado` só é aceito com armazenamento em memória.

## Rodar

```bash
pip install -e ".[backend]"
varejo-backend --config configs/backend_local.yaml          # http://localhost:8080/docs
docker build -f backend/Dockerfile -t varejo-backend .
```

A implantação no Cloud Run está em [`deploy/README.md`](../deploy/README.md).
