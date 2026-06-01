# Errores 502 Bad Gateway — Guía de Diagnóstico y Resolución

## ¿Qué es un error 502?

El error HTTP 502 Bad Gateway indica que un servidor actuando como gateway o proxy recibió una respuesta inválida del servidor upstream. En nuestra arquitectura, esto ocurre tipicamente cuando:

- El servidor de aplicación (backend) no está disponible
- El servidor de aplicación tardó demasiado en responder (timeout)
- Hubo un error interno en el backend antes de enviar una respuesta válida
- El load balancer no puede alcanzar ninguna instancia del servicio

---

## Causas más frecuentes

### 1. Servicio caído o reiniciando
El backend puede estar en proceso de reinicio (deploy, crash, actualización). Duración típica: 30 segundos a 3 minutos.

**Verificar**: Panel de estado en https://status.empresa.com

### 2. Timeout de conexión
El servicio tardó más del límite configurado (por defecto 30 segundos) en responder.

**Causas comunes**:
- Consulta a base de datos lenta (falta de índices, tabla grande)
- Llamada a API externa con latencia alta
- Proceso de larga duración bloqueando el hilo

### 3. Memoria insuficiente (OOM)
El proceso del servidor fue terminado por el sistema operativo por consumo excesivo de RAM.

**Señales**: Los logs muestran `OOMKilled` o `Killed` justo antes del 502.

### 4. Certificados SSL inválidos entre servicios
Si la comunicación interna entre servicios usa HTTPS y un certificado expiró, el proxy rechazará la conexión.

### 5. Límite de conexiones alcanzado
El pool de conexiones a la base de datos está agotado, el backend rechaza nuevas peticiones.

---

## Pasos de diagnóstico

### Paso 1: Confirmar el alcance del problema
```
- ¿El error afecta a todos los usuarios o solo algunos?
- ¿El error ocurre en todas las rutas o solo en algunas?
- ¿Cuándo comenzó? (correlacionar con deploys recientes)
```

### Paso 2: Verificar el estado del servicio
```bash
# Verificar pods en Kubernetes
kubectl get pods -n produccion

# Ver logs del pod con error
kubectl logs <pod-name> -n produccion --previous

# Verificar el estado del deployment
kubectl describe deployment <nombre-servicio> -n produccion
```

### Paso 3: Revisar logs del proxy/nginx
Ubicación de logs:
- Nginx: `/var/log/nginx/error.log`
- Apache: `/var/log/apache2/error.log`
- AWS ALB: CloudWatch Logs > `/aws/alb/<nombre-alb>`

Buscar líneas que contengan: `upstream timed out`, `connect() failed`, `no live upstreams`

### Paso 4: Verificar métricas de la aplicación
En el dashboard de Grafana (ver guía de acceso al dashboard):
- CPU y memoria del servicio
- Latencia de respuesta p95/p99
- Tasa de errores por ruta
- Conexiones activas a la base de datos

### Paso 5: Probar conectividad directa al backend
```bash
# Desde el servidor proxy, testear conexión al backend
curl -v http://backend-interno:8080/health

# Si hay timeout, probar con mayor timeout
curl -v --max-time 60 http://backend-interno:8080/health
```

---

## Soluciones según causa

### Servicio caído
```bash
# Reiniciar el servicio (Kubernetes)
kubectl rollout restart deployment/<nombre> -n produccion

# Con Docker Compose
docker-compose restart <nombre-servicio>

# Con systemd
sudo systemctl restart nombre-servicio
```

### Timeout: aumentar límite temporalmente
En la configuración de Nginx:
```nginx
proxy_connect_timeout 60s;
proxy_send_timeout 60s;
proxy_read_timeout 60s;
```

### OOM: aumentar memoria del contenedor
En el deployment de Kubernetes, ajustar `resources.limits.memory`.
Solución definitiva: optimizar el código para reducir uso de RAM.

### Pool de conexiones agotado
Ajustar `max_connections` en el pool de la aplicación o escalar horizontalmente el número de réplicas.

---

## Escalado del problema

| Severidad | Criterio | Tiempo de respuesta |
|-----------|----------|---------------------|
| P1 - Crítico | Todos los usuarios afectados, producción caída | 15 minutos |
| P2 - Alto | +50% de usuarios afectados | 1 hora |
| P3 - Medio | Funcionalidad parcialmente degradada | 4 horas |
| P4 - Bajo | Error intermitente, baja frecuencia | Próximo sprint |

**Contacto de guardia**: oncall@empresa.com o Slack #incidentes-produccion

---

## Prevención

- Configurar health checks en todos los servicios
- Implementar circuit breakers para llamadas a servicios externos
- Definir timeouts apropiados en cada nivel de la arquitectura
- Configurar alertas de Grafana para latencia p99 > 5 segundos
- Revisar y limpiar consultas lentas a la base de datos semanalmente
