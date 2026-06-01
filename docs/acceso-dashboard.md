# Acceso al Dashboard — Guía Completa

## URL y requisitos de acceso

**URL del dashboard**: https://dashboard.empresa.com

### Requisitos previos

Para acceder al dashboard de administración necesitás cumplir **todos** estos requisitos:

1. **Cuenta corporativa activa**: email del dominio @empresa.com o @filial.empresa.com
2. **Rol asignado**: mínimo rol "Viewer" para acceso de solo lectura
3. **MFA configurado**: obligatorio desde enero 2025 (ver guía de autenticación)
4. **Red corporativa o VPN activa**: el dashboard no es accesible desde internet sin VPN
5. **Navegador compatible**: Chrome 110+, Firefox 115+, Edge 110+ (ver tabla de compatibilidad)

---

## Permisos necesarios por sección

| Sección del Dashboard | Viewer | Operator | Admin | Super Admin |
|-----------------------|--------|----------|-------|-------------|
| Panel principal (métricas) | ✅ | ✅ | ✅ | ✅ |
| Reportes estándar | ✅ | ✅ | ✅ | ✅ |
| Exportar reportes a CSV/Excel | ❌ | ✅ | ✅ | ✅ |
| Reportes históricos +90 días | ❌ | ❌ | ✅ | ✅ |
| Gestión de usuarios (ver) | ❌ | ✅ | ✅ | ✅ |
| Gestión de usuarios (crear/editar) | ❌ | ❌ | ✅ | ✅ |
| Gestión de usuarios (eliminar/roles) | ❌ | ❌ | ❌ | ✅ |
| Configuración del sistema | ❌ | ❌ | ✅ | ✅ |
| Logs y auditoría | ❌ | ❌ | ✅ | ✅ |
| Facturación y suscripción | ❌ | ❌ | ❌ | ✅ (Billing) |
| Configuración de seguridad | ❌ | ❌ | ❌ | ✅ |

> **Nota**: "Billing Admin" es un rol independiente que puede asignarse junto a otros roles.

---

## Problemas comunes al acceder al dashboard

### Pantalla en blanco al cargar

**Causas más frecuentes y soluciones:**

**1. Caché del navegador corrupto** (causa más común)
→ Ver sección "Cómo limpiar caché" más abajo.

**2. VPN no conectada o desconectada**
- Verificar que el ícono de VPN esté activo (verde) en la barra de sistema
- Si la VPN se desconectó durante la sesión, reconectar y recargar la página (F5)
- Comando de verificación: navegar a https://check.empresa.com — debe mostrar "Conectado desde red interna"

**3. Extensión del navegador bloqueando scripts**
- Probar en **modo incógnito** (Ctrl+Shift+N en Chrome, Ctrl+Shift+P en Firefox)
- Si funciona en incógnito, deshabilitar extensiones una por una para identificar la culpable
- Las extensiones más problemáticas: bloqueadores de ads, uBlock Origin, Privacy Badger

**4. Sesión expirada**
- Si la sesión venció, el dashboard puede mostrar una pantalla en blanco en lugar de redirigir al login
- Solución: cerrar completamente el navegador, reabrirlo y volver a https://dashboard.empresa.com

**5. Deploy en curso**
- Durante los deploys (generalmente entre 22:00 y 23:00 UTC-3), puede haber 2-3 minutos de pantalla en blanco
- Verificar en https://status.empresa.com si hay un mantenimiento activo

---

### Carga infinita / spinner que no termina

**Pasos de diagnóstico:**

1. Abrir las **DevTools** del navegador (F12) y ver la pestaña "Console"
2. Si hay errores en rojo, copiarlos y reportarlos al soporte
3. Ver la pestaña "Network" y filtrar por estado `4xx` o `5xx` para identificar qué solicitud falla

**Causas y soluciones:**

| Error en Network | Causa probable | Solución |
|-----------------|----------------|----------|
| `401 Unauthorized` en `/api/me` | Token expirado | Cerrar sesión y volver a ingresar |
| `403 Forbidden` en `/api/dashboard` | Sin permisos de acceso | Solicitar rol adecuado |
| `502 Bad Gateway` en cualquier request | Backend caído | Esperar o reportar incidente |
| `ERR_NAME_NOT_RESOLVED` | VPN no conectada | Conectar VPN |
| Timeout sin respuesta | Servicio sobrecargado | Esperar e intentar en 5 minutos |

---

### Widgets sin datos o con datos desactualizados

**Frecuencia de actualización de datos:**
- Métricas en tiempo real (usuarios activos, transacciones): actualización cada 30 segundos
- Gráficos del día: actualización cada 5 minutos
- Reportes históricos: se regeneran diariamente a las 2:00 AM (UTC-3)
- Reportes de facturación: se actualizan al cierre de cada mes

**Si los datos están desactualizados:**
1. Hacer clic en el ícono de refresh (↻) de cada widget
2. Verificar que el filtro de fechas del widget no esté en un rango incorrecto
3. Si los datos tienen más de 30 minutos de retraso: reportar en soporte

**Widgets que muestran "Sin datos":**
- Verificar que tengas permisos para ver esa métrica
- Confirmar que el rango de fechas seleccionado tenga datos (ej: no seleccionar fechas futuras)
- Si el widget nunca mostró datos, puede ser un problema de configuración: contactar a soporte@empresa.com

---

## Cómo limpiar la caché del navegador para el dashboard

### Chrome (recomendado)

1. Abrir una pestaña con el dashboard cargado (o cualquier pestaña)
2. Presionar **Ctrl + Shift + Delete** (Windows/Linux) o **Cmd + Shift + Delete** (Mac)
3. En el diálogo que aparece:
   - Rango de tiempo: seleccionar **"Todo el tiempo"**
   - Marcar: ✅ **Cookies y otros datos de sitios** y ✅ **Imágenes y archivos en caché**
   - (Opcional pero recomendado) Marcar también: ✅ **Datos de formularios con autocompletar**
4. Hacer clic en **"Borrar datos"**
5. Cerrar todas las pestañas del dashboard
6. Abrir https://dashboard.empresa.com nuevamente

**Alternativa rápida (solo caché, sin borrar sesión):**
- Con el dashboard abierto, presionar **Ctrl + Shift + R** (Windows) o **Cmd + Shift + R** (Mac) para hard reload

### Firefox

1. Presionar **Ctrl + Shift + Delete**
2. En "Rango de tiempo a eliminar": seleccionar **"Todo"**
3. Marcar: ✅ **Cookies** y ✅ **Caché**
4. Confirmar con "Aceptar"

### Edge

1. Presionar **Ctrl + Shift + Delete**
2. Rango de tiempo: **"Todo el tiempo"**
3. Marcar: ✅ **Cookies y otros datos de sitio** y ✅ **Imágenes y archivos almacenados en caché**
4. Clic en **"Borrar ahora"**

### Safari (macOS)

1. Menú Safari > Configuración > Privacidad
2. Hacer clic en "Gestionar datos de sitios web"
3. Buscar "empresa.com" y eliminar los datos
4. También ir a Menú Desarrollador > Vaciar cachés (activar el menú en Avanzado si no está visible)

---

## Compatibilidad de navegadores

| Navegador | Estado | Versión mínima | Notas |
|-----------|--------|----------------|-------|
| Chrome | ✅ Recomendado | 110+ | Mejor rendimiento y soporte |
| Firefox | ✅ Soportado | 115+ | Funciona correctamente |
| Edge (Chromium) | ✅ Soportado | 110+ | Basado en Chromium |
| Safari | ⚠️ Soporte parcial | 16.4+ | Algunos widgets pueden no funcionar |
| Opera | ⚠️ Sin garantía | Reciente | No probado oficialmente |
| Internet Explorer | ❌ No soportado | — | Fin de vida, no usar |
| Edge Legacy | ❌ No soportado | — | Reemplazado por Edge Chromium |

**Recomendación**: usar Chrome o Firefox en su versión más reciente para la mejor experiencia.

---

## Cómo solicitar acceso si no tenés permisos

### Proceso estándar (hasta 1 día hábil)

1. **Enviar un email a soporte@empresa.com** con el asunto: `Solicitud de acceso al dashboard`

   Incluir en el cuerpo:
   ```
   Nombre completo: [Tu nombre]
   Email corporativo: [tu@empresa.com]
   Área/Departamento: [tu área]
   Cargo: [tu puesto]

   Acceso solicitado: [Viewer / Operator / Admin]
   Sección específica (si aplica): [ej: solo Reportes de Facturación]

   Justificación:
   [Explicar por qué necesitás este acceso y para qué lo vas a usar]

   Aprobación del responsable de área: [Poner en CC a tu jefe directo]
   ```

2. **El jefe directo en CC debe responder** al email aprobando la solicitud (una línea es suficiente).

3. **El equipo de soporte procesa el acceso** y confirma por email cuando esté activo.

### Proceso urgente (fuera de horario o P1)

Si necesitás acceso de forma urgente (ej: durante un incidente y no tenés visibilidad de las métricas):

1. Enviar mensaje en el canal de Slack **#solicitudes-acceso-urgente**
2. Incluir: nombre, email, acceso solicitado, motivo de urgencia, nombre del gerente que aprueba
3. El equipo de guardia procesará la solicitud en el menor tiempo posible

### Acceso temporal (para proveedores o consultores externos)

Para usuarios externos (no @empresa.com):
- Requiere aprobación del Gerente de Área y del equipo de Seguridad
- El acceso temporal tiene un vencimiento máximo de 30 días
- Contactar a security@empresa.com con la solicitud formal

---

## Preguntas frecuentes

**¿Puedo acceder al dashboard desde mi teléfono?**
Sí, el dashboard es responsive. Sin embargo, la experiencia en mobile es limitada. Se recomienda usar una tablet o computadora para trabajar cómodamente.

**¿El dashboard funciona offline?**
No. Requiere conexión activa a internet y VPN. No hay modo offline.

**¿Puedo tener múltiples pestañas del dashboard abiertas?**
Sí, no hay problema. Las sesiones son compartidas entre pestañas del mismo navegador.

**Mi colega tiene acceso pero yo no, aunque tengo el mismo rol:**
Verificar en Admin > Usuarios que ambos tengan efectivamente el mismo rol asignado. Los roles se asignan individualmente, no por área. Solicitar al administrador que verifique tu configuración de permisos.

**¿Los datos del dashboard son en tiempo real?**
Las métricas clave (usuarios activos, transacciones del momento) se actualizan cada 30 segundos. Los reportes históricos y gráficos tienen una frecuencia de actualización de 5 minutos. Ver la sección "Widgets sin datos" para más detalle.
