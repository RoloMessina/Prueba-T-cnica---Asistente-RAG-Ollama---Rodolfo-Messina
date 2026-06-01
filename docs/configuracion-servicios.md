# Configuración y Gestión de Servicios

Esta guía cubre cómo gestionar, reiniciar y monitorear los servicios del sistema.

---

## Reinicio del Servicio de Autenticación

El servicio de autenticación (`auth-service`) gestiona los tokens JWT y las sesiones de usuario. Reiniciarlo cierra todas las sesiones activas, por lo que debe hacerse con precaución.

### Cuándo reiniciar
- El servicio no responde al health check: `GET http://auth-internal.empresa.local:8080/actuator/health`
- Los usuarios reportan que no pueden iniciar sesión y los logs muestran errores internos
- Después de actualizar variables de entorno de autenticación

### Procedimiento de reinicio

**En Kubernetes:**
```bash
# 1. Verificar el estado actual
kubectl get pods -n produccion -l app=auth-service

# 2. Ver logs antes de reiniciar (para diagnosticar la causa)
kubectl logs -l app=auth-service -n produccion --tail=50

# 3. Reiniciar con rolling update (sin downtime)
kubectl rollout restart deployment/auth-service -n produccion

# 4. Esperar a que el rollout termine
kubectl rollout status deployment/auth-service -n produccion

# 5. Verificar health check
curl -s http://auth-internal.empresa.local:8080/actuator/health | jq .
```

**Con Docker Compose (ambiente local/staging):**
```bash
docker-compose restart auth-service

# Ver que levantó correctamente
docker-compose logs auth-service --tail=30
```

**Con systemd:**
```bash
sudo systemctl restart auth-service
sudo systemctl status auth-service
```

### Impacto del reinicio
- Todos los usuarios deberán iniciar sesión nuevamente
- Los tokens JWT en curso dejan de ser válidos inmediatamente
- Las integraciones que usen API Keys NO se ven afectadas
- Duración del reinicio: entre 15 y 45 segundos

---

## Reinicio del Servicio de Base de Datos

**ADVERTENCIA**: Reiniciar la base de datos es una operación de alto impacto. Nunca hacerlo sin confirmar que no hay transacciones críticas en curso.

### Verificar antes de reiniciar
```sql
-- Ver conexiones activas y transacciones en curso
SELECT pid, usename, application_name, state, query_start, query
FROM pg_stat_activity
WHERE state != 'idle'
ORDER BY query_start ASC;

-- Verificar que no haya transacciones largas (más de 5 minutos)
SELECT pid, now() - xact_start AS duration, state
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY duration DESC;
```

### Procedimiento de reinicio seguro

```bash
# 1. Notificar en el canal #incidentes-produccion con 5 minutos de anticipación

# 2. Poner la aplicación en modo mantenimiento (si es posible)
kubectl set env deployment/api-gateway MAINTENANCE_MODE=true -n produccion

# 3. Esperar a que las transacciones en curso terminen (máx 2 minutos)
# Verificar con la consulta SQL de arriba

# 4. Reiniciar PostgreSQL
sudo systemctl restart postgresql-15

# O en Kubernetes:
kubectl rollout restart statefulset/postgres -n bases-de-datos

# 5. Verificar que levantó
pg_isready -h db-primary.empresa.local -p 5432

# 6. Salir del modo mantenimiento
kubectl set env deployment/api-gateway MAINTENANCE_MODE=false -n produccion

# 7. Verificar que la aplicación conecta correctamente
curl -s https://api.empresa.com/health | jq .
```

### Failover a la réplica (lectura)
Si el servidor primario está caído y necesitás acceso de lectura urgente:
```bash
# Cambiar la variable de entorno de DB_HOST en la aplicación
kubectl set env deployment/app-backend DB_HOST=db-replica.empresa.local -n produccion
```
**Nota**: La réplica es solo lectura. Las escrituras fallarán. Solo usar como medida de emergencia temporal.

---

## Variables de Entorno Importantes

### Dónde están configuradas

| Ambiente | Ubicación |
|----------|-----------|
| Producción | Kubernetes Secrets + ConfigMaps en namespace `produccion` |
| Staging | Kubernetes Secrets + ConfigMaps en namespace `staging` |
| Local/Dev | Archivo `.env` en la raíz del repositorio |
| CI/CD | Variables secretas en GitLab CI / GitHub Actions |

### Variables críticas

```bash
# Base de datos
DATABASE_URL=postgresql://usuario:password@db-primary.empresa.local:5432/app_production
DATABASE_REPLICA_URL=postgresql://usuario:password@db-replica.empresa.local:5432/app_production
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10

# Autenticación
JWT_SECRET_KEY=<clave-secreta-256-bits>
JWT_ALGORITHM=RS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
JWT_REFRESH_TOKEN_EXPIRE_DAYS=30

# Cache
REDIS_URL=redis://redis.empresa.local:6379/0
CACHE_DEFAULT_TTL=300

# Servicios externos
SENDGRID_API_KEY=<api-key>
TWILIO_ACCOUNT_SID=<sid>
TWILIO_AUTH_TOKEN=<token>
AWS_ACCESS_KEY_ID=<key-id>
AWS_SECRET_ACCESS_KEY=<secret>
AWS_S3_BUCKET_UPLOADS=empresa-uploads-prod

# Configuración de la aplicación
APP_ENV=production
LOG_LEVEL=WARNING
DEBUG=false
SECRET_KEY=<clave-aleatoria-512-bits>
ALLOWED_HOSTS=api.empresa.com,dashboard.empresa.com
CORS_ORIGINS=https://dashboard.empresa.com

# Feature flags
FEATURE_NEW_DASHBOARD=true
FEATURE_BETA_API_V3=false
MAINTENANCE_MODE=false
```

### Cómo modificar variables en producción

```bash
# Ver variables actuales de un deployment
kubectl get configmap app-config -n produccion -o yaml

# Editar el ConfigMap
kubectl edit configmap app-config -n produccion

# Para secretos (valores sensibles)
kubectl get secret app-secrets -n produccion -o yaml

# Crear o actualizar un secreto
kubectl create secret generic app-secrets \
  --from-literal=JWT_SECRET_KEY="nuevo-valor" \
  -n produccion --dry-run=client -o yaml | kubectl apply -f -

# IMPORTANTE: Después de cambiar variables, reiniciar el deployment
kubectl rollout restart deployment/app-backend -n produccion
```

---

## Puertos Utilizados por Cada Servicio

| Servicio | Puerto interno | Puerto externo | Protocolo |
|----------|---------------|----------------|-----------|
| API Gateway (Nginx) | 80, 443 | 80, 443 | HTTP/HTTPS |
| App Backend | 8000 | — (solo interno) | HTTP |
| Auth Service | 8080 | — (solo interno) | HTTP |
| PostgreSQL (primario) | 5432 | — (solo interno) | TCP |
| PostgreSQL (réplica) | 5432 | — (solo interno) | TCP |
| Redis | 6379 | — (solo interno) | TCP |
| RabbitMQ | 5672 | — (solo interno) | AMQP |
| RabbitMQ Management UI | 15672 | 15672 | HTTP |
| Grafana (monitoreo) | 3000 | 443 (via proxy) | HTTP |
| n8n (automatización) | 5678 | 5678 | HTTP |
| ChromaDB (vector store) | 8000 | 8000 | HTTP |

**Regla general**: Los puertos de bases de datos y servicios internos NO están expuestos al exterior. Solo son accesibles desde dentro de la red privada o mediante VPN.

---

## Verificar que un Servicio Está Corriendo (Health Checks)

### Verificación rápida de todos los servicios
```bash
#!/bin/bash
# Script: check-health.sh

services=(
  "API Gateway|https://api.empresa.com/health"
  "Auth Service|http://auth-internal.empresa.local:8080/actuator/health"
  "Notification|http://notifications.empresa.local:8082/ping"
)

for service_info in "${services[@]}"; do
  name="${service_info%%|*}"
  url="${service_info##*|}"
  status=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "$url")
  
  if [ "$status" = "200" ]; then
    echo "✅ $name: OK"
  else
    echo "❌ $name: FALLO (HTTP $status)"
  fi
done

# Verificar PostgreSQL
if pg_isready -h db-primary.empresa.local -p 5432 -q; then
  echo "✅ PostgreSQL: OK"
else
  echo "❌ PostgreSQL: FALLO"
fi

# Verificar Redis
if redis-cli -h redis.empresa.local ping | grep -q PONG; then
  echo "✅ Redis: OK"
else
  echo "❌ Redis: FALLO"
fi
```

### Verificación en Kubernetes
```bash
# Estado general de todos los pods
kubectl get pods -n produccion

# Pods que no están en estado Running/Completed
kubectl get pods -n produccion | grep -v "Running\|Completed\|NAME"

# Detalles de un pod con problemas
kubectl describe pod <nombre-del-pod> -n produccion

# Eventos recientes del namespace
kubectl get events -n produccion --sort-by='.lastTimestamp' | tail -20
```

---

## Logs: Dónde Encontrarlos y Cómo Interpretarlos

### Ubicación de logs

| Servicio | Ubicación en servidor | Comando Kubernetes |
|----------|----------------------|-------------------|
| App Backend | `/var/log/app/app.log` | `kubectl logs -l app=backend -n produccion` |
| Auth Service | `/var/log/auth/auth.log` | `kubectl logs -l app=auth-service -n produccion` |
| Nginx/API GW | `/var/log/nginx/access.log`, `/var/log/nginx/error.log` | `kubectl logs -l app=nginx -n produccion` |
| PostgreSQL | `/var/log/postgresql/postgresql-15-main.log` | `kubectl logs -l app=postgres -n produccion` |
| Workers | `/var/log/workers/worker.log` | `kubectl logs -l app=worker -n produccion` |

### Niveles de log y cuándo preocuparse

| Nivel | Significado | Acción requerida |
|-------|------------|-----------------|
| DEBUG | Información detallada de flujo (solo en dev) | Ninguna |
| INFO | Operaciones normales del sistema | Ninguna |
| WARNING | Situación inesperada pero manejada | Monitorear si aumenta |
| ERROR | Error que afecta a una operación específica | Investigar la causa |
| CRITICAL | Error grave, el sistema puede estar comprometido | Acción inmediata |

### Comandos útiles para analizar logs

```bash
# Ver logs en tiempo real
kubectl logs -f -l app=backend -n produccion

# Filtrar solo errores
kubectl logs -l app=backend -n produccion | grep -E "ERROR|CRITICAL"

# Ver logs del último deploy (pods anteriores)
kubectl logs -l app=backend -n produccion --previous

# Contar errores por tipo
kubectl logs -l app=backend -n produccion | grep "ERROR" | \
  awk '{print $NF}' | sort | uniq -c | sort -rn

# Buscar errores en un rango de tiempo específico
kubectl logs -l app=backend -n produccion --since=1h | grep ERROR
```

### Formato estándar de los logs

Los logs de la aplicación siguen formato JSON estructurado:
```json
{
  "timestamp": "2025-05-01T14:23:45.123Z",
  "level": "ERROR",
  "service": "auth-service",
  "request_id": "req_abc123",
  "user_id": "usr_456",
  "message": "Token validation failed: signature mismatch",
  "error_code": "AUTH_TOKEN_INVALID",
  "duration_ms": 12
}
```

Para parsear y analizar logs JSON:
```bash
# Ver solo los mensajes de error con su request_id
kubectl logs -l app=backend -n produccion | \
  jq -r 'select(.level == "ERROR") | "\(.timestamp) [\(.request_id)] \(.message)"'
```

### Integración con Grafana Loki (búsqueda centralizada)
Todos los logs se envían automáticamente a Grafana Loki. Para buscar en la interfaz web:

1. Acceder a https://grafana.empresa.com
2. Ir a "Explore" en el menú izquierdo
3. Seleccionar el datasource "Loki"
4. Usar LogQL para filtrar:
   ```
   {namespace="produccion", app="backend"} |= "ERROR" | json | duration_ms > 5000
   ```
