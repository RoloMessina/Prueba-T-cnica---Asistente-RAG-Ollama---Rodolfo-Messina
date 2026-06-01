# Guía de Errores Frecuentes — Diagnóstico y Resolución

Esta guía cubre los errores más comunes reportados al equipo de soporte. Para cada error se indica la causa probable, los pasos de diagnóstico y la solución recomendada.

---

## Error 502 Bad Gateway

### ¿Qué significa?
El proxy o load balancer recibió una respuesta inválida (o ninguna) del servidor de backend. El servidor está "arriba" pero no puede procesar la solicitud correctamente.

### Causas más frecuentes
- El servicio de backend se está reiniciando (deploy, crash)
- El backend tardó más del timeout configurado en responder (por defecto 30s)
- El proceso del backend fue terminado por OOM (falta de memoria)
- Error interno en el backend antes de enviar cabeceras HTTP

### Diagnóstico
```bash
# Ver estado del servicio
kubectl get pods -n produccion | grep -v Running

# Ver logs del pod afectado
kubectl logs <pod-name> -n produccion --previous --tail=100

# Ver logs del proxy/nginx
tail -100 /var/log/nginx/error.log | grep "502\|upstream"
```

### Solución
```bash
# Reiniciar el deployment
kubectl rollout restart deployment/<nombre-servicio> -n produccion

# Verificar que levantó correctamente
kubectl rollout status deployment/<nombre-servicio> -n produccion
```

Si el problema persiste después del reinicio, escalar a nivel P1 en #incidentes-produccion.

---

## Error 503 Service Unavailable

### ¿Qué significa?
El servidor está temporalmente incapaz de manejar la solicitud. A diferencia del 502, el servidor sabe que no puede atender la petición (mantenimiento, sobrecarga, sin réplicas disponibles).

### Causas más frecuentes
- Modo de mantenimiento activado deliberadamente
- Todas las instancias del servicio están caídas o saturadas
- El health check del load balancer está fallando y sacó las instancias del pool
- Límite de conexiones o rate limit alcanzado

### Diagnóstico
1. Verificar en el panel de administración si el **modo mantenimiento** está activo
2. Revisar el número de réplicas disponibles: `kubectl get deploy -n produccion`
3. Revisar métricas de CPU/memoria en Grafana para detectar saturación
4. Buscar en logs del load balancer: `no healthy upstream`

### Solución
- Si es mantenimiento planificado: esperar a que finalice (verificar en status.empresa.com)
- Si es saturación: escalar horizontalmente el servicio
  ```bash
  kubectl scale deployment/<nombre> --replicas=5 -n produccion
  ```
- Si el health check falla: revisar que el endpoint `/health` responda correctamente

---

## Error 401 Unauthorized

### ¿Qué significa?
La solicitud no incluye credenciales de autenticación válidas. El cliente no se ha identificado.

### Causas más frecuentes
- Token JWT expirado (TTL predeterminado: 1 hora)
- Token no incluido en el header `Authorization: Bearer <token>`
- API Key inválida o revocada
- Sesión cerrada por inactividad

### Diagnóstico
Verificar el token JWT en https://jwt.io para confirmar:
- El campo `exp` (expiry) no está en el pasado
- El campo `iss` (issuer) coincide con `auth.empresa.com`
- La firma es válida con la clave pública del servicio

### Solución para usuarios finales
1. Cerrar sesión y volver a ingresar
2. Si usa API Key, regenerarla en el panel de usuario > Seguridad > API Keys

### Solución para integraciones/APIs
```python
# Verificar expiración antes de usar el token
import jwt
from datetime import datetime

decoded = jwt.decode(token, options={"verify_signature": False})
if decoded["exp"] < datetime.utcnow().timestamp():
    token = refresh_access_token(refresh_token)
```

---

## Error 403 Forbidden

### ¿Qué significa?
El servidor identificó al usuario correctamente (401 no aplica) pero el usuario **no tiene permisos** para acceder al recurso solicitado.

### Causas más frecuentes
- El rol del usuario es insuficiente para la acción solicitada
- El recurso pertenece a otra organización/tenant
- El usuario fue deshabilitado o suspendido
- Restricción por IP (el usuario está fuera de la red autorizada)

### Diagnóstico
1. Verificar el rol actual del usuario en Admin > Usuarios > [usuario] > Permisos
2. Revisar si el recurso tiene restricciones adicionales de acceso
3. Verificar en los logs de auditoría el motivo exacto del rechazo
4. Confirmar que el usuario no está en lista de IPs bloqueadas

### Solución
- Si es un problema de roles: solicitar cambio de rol según el proceso en la guía de acceso al dashboard
- Si es restricción por IP: conectarse desde la red corporativa o VPN
- Si la cuenta está suspendida: contactar a security@empresa.com

---

## Timeouts de Conexión

### Tipos de timeout

| Tipo | Qué significa | Código HTTP |
|------|--------------|-------------|
| Connection timeout | No se pudo establecer conexión con el servidor | 503 o sin respuesta |
| Read timeout | El servidor aceptó la conexión pero no envió respuesta a tiempo | 504 |
| Gateway timeout | El proxy no recibió respuesta del backend en tiempo | 504 |

### Causas más frecuentes
- Consulta a la base de datos sin índices en tablas grandes
- Procesamiento de archivos grandes (importaciones, exportaciones)
- Llamada a API externa con latencia alta o caída
- Deadlocks en la base de datos

### Diagnóstico
```sql
-- Consultas lentas activas en PostgreSQL
SELECT pid, now() - pg_stat_activity.query_start AS duration, query
FROM pg_stat_activity
WHERE state = 'active' AND now() - pg_stat_activity.query_start > interval '5 seconds'
ORDER BY duration DESC;
```

```bash
# Ver trazas de timeout en logs de aplicación
grep -E "TimeoutError|ReadTimeout|ConnectionTimeout" /var/log/app/error.log | tail -50
```

### Solución inmediata
- Para operaciones largas esperadas (importaciones masivas): usar endpoint asíncrono `/import/async` que devuelve un job_id
- Para timeouts de DB: matar la consulta problemática con `SELECT pg_terminate_backend(pid)`
- Aumentar timeout solo si es absolutamente necesario y de forma temporal

---

## Errores de Base de Datos

### Connection refused / Cannot connect to database
**Síntoma**: Los logs muestran `FATAL: could not connect to server` o `connection refused`.

**Diagnóstico**:
```bash
# Verificar que el servicio de DB está corriendo
pg_isready -h db-primary.empresa.local -p 5432

# Ver logs de PostgreSQL
tail -50 /var/log/postgresql/postgresql-15-main.log
```

**Solución**:
```bash
# Reiniciar PostgreSQL (solo si estás seguro de que es seguro hacerlo)
sudo systemctl restart postgresql

# En Kubernetes
kubectl rollout restart statefulset/postgres -n bases-de-datos
```

### Too many connections
**Síntoma**: `FATAL: sorry, too many clients already`.

**Diagnóstico**:
```sql
-- Ver conexiones actuales
SELECT count(*), state FROM pg_stat_activity GROUP BY state;

-- Ver límite configurado
SHOW max_connections;
```

**Solución inmediata**: Terminar conexiones idle antiguas:
```sql
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE state = 'idle' AND query_start < NOW() - INTERVAL '10 minutes';
```

**Solución definitiva**: Configurar PgBouncer como connection pooler.

### Deadlock detected
**Síntoma**: `ERROR: deadlock detected`.

Los deadlocks son automáticamente resueltos por PostgreSQL (uno de los procesos se cancela). Sin embargo, si son frecuentes, indican un problema de diseño en el acceso concurrente.

**Diagnóstico**:
```bash
grep "deadlock" /var/log/postgresql/postgresql-15-main.log | tail -20
```

Revisar el orden de adquisición de locks en el código de la aplicación.

### Disk full — base de datos no puede escribir
**Síntoma**: `ERROR: could not write to file`, transacciones fallando masivamente.

**Solución de emergencia**:
```bash
# Verificar espacio en disco
df -h /var/lib/postgresql

# Liberar logs de WAL antiguos si es seguro
vacuumdb --all --full --analyze
```

Escalar inmediatamente a P1 si el disco está al 90%+.

---

## Cómo Reportar un Error No Listado

Si el error que experimentás no está en esta guía, seguir estos pasos para reportarlo correctamente:

### Información a recopilar antes de reportar

1. **Mensaje de error completo**: copiar el texto exacto, incluyendo códigos de error
2. **URL o endpoint afectado**: la ruta exacta donde ocurrió el error
3. **Hora exacta del error**: con zona horaria (UTC-3 Argentina)
4. **Frecuencia**: ¿ocurre siempre, a veces, bajo ciertas condiciones?
5. **Pasos para reproducirlo**: descripción detallada de cómo llegar al error
6. **Capturas de pantalla**: si es un error visual en el frontend
7. **Logs relevantes**: si tenés acceso a logs, adjuntar las líneas cercanas al error
8. **ID de solicitud/Request ID**: si aparece en la respuesta del error (header `X-Request-Id`)

### Canales de reporte

| Urgencia | Canal | Tiempo de respuesta |
|----------|-------|---------------------|
| Producción caída (P1) | Slack #incidentes-produccion + oncall@empresa.com | 15 min |
| Error afecta muchos usuarios (P2) | Ticket en soporte@empresa.com | 1 hora |
| Error puntual o intermitente (P3-P4) | Portal de soporte: https://soporte.empresa.com | 4-24 horas |

### Plantilla de reporte

```
Asunto: [P2] Error 500 en endpoint /api/facturas al exportar PDF

Descripción: Al hacer clic en "Exportar PDF" en la sección de Facturación,
la descarga nunca comienza y aparece un error 500 en la consola del navegador.

Pasos para reproducir:
1. Ir a Facturación > Historial
2. Seleccionar cualquier factura del mes actual
3. Hacer clic en "Descargar PDF"
4. El spinner aparece por 30 segundos y luego aparece el error

Frecuencia: Ocurre el 100% de las veces, desde hoy a las 14:30 UTC-3.
Antes de esa hora funcionaba correctamente.

Request ID: req_abc123xyz
Usuario afectado: juan.perez@empresa.com
Navegador: Chrome 124 en Windows 11
```
