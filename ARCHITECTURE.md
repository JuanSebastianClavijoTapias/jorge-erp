# Arquitectura del Sistema ERP Jorge
## Diseño Técnico Integral: Base de Datos, Tiempo Real, Escalabilidad y Sistema de Diseño Visual

Este documento es la **referencia de arquitectura canónica** del sistema **ERP Jorge**, un sistema de planificación de recursos empresariales diseñado para empresas manufactureras con alto volumen de productos, operaciones de producción intensivas y un módulo especializado de monitoreo de productividad de operarios en tiempo real.

---

## 0. Visión General y Principios de Diseño

### Filosofía Arquitectónica

El sistema se construye sobre cuatro principios que guían cada decisión técnica:

1. **Modularidad sin acoplamiento fuerte**: Cada módulo funcional es una aplicación Django independiente. Los módulos se comunican exclusivamente a través de claves foráneas bien definidas o mediante señales Django (`post_save`), nunca mediante importaciones directas de lógica de negocio entre apps.
2. **Escritura consistente, lectura rápida**: Las escrituras transaccionales van al nodo primario PostgreSQL. Todas las lecturas de dashboards y reportes van a la réplica de lectura. Los datos de mayor frecuencia de acceso se sirven desde Redis.
3. **Tiempo real sin colapso de la DB**: Los eventos de planta llegan por WebSocket y se materializan primero en Redis (latencia <1ms) antes de persistirse en PostgreSQL. El frontend nunca ve stale data, y la base de datos nunca se ve sobrecargada por polling masivo.
4. **Escalabilidad horizontal desde el diseño**: Los componentes stateless (Django workers) escalan por réplica. Los componentes stateful (Redis, PostgreSQL) escalan por clustering. Los límites de esta escala son definidos y documentados.

### Módulos Funcionales del ERP

| Módulo Django App | Dominio Funcional | Prioridad |
|---|---|---|
| `users` | Identidad, roles, perfiles de operarios | Core |
| `products` | Catálogo, BOM (fórmulas), inventario | Core |
| `production` | Órdenes de fabricación, líneas, tareas, asignaciones | Core |
| `monitoring` | Ingesta de eventos en tiempo real, WebSocket, caché | Core |
| `sales` | Clientes, pedidos de venta, facturación | Extensión |
| `purchases` | Proveedores, órdenes de compra, recepción | Extensión |
| `hr` | Turnos, asistencia, nómina de planta | Extensión |
| `quality` | Inspecciones, no conformidades, control de calidad | Extensión |
| `finance` | Centros de costo, asientos contables, pagos | Extensión |

---

## 1. Arquitectura de Base de Datos y Relaciones

El diseño de datos sigue una estructura modular que mantiene la coherencia transaccional del ERP clásico mientras soporta la ingesta masiva de eventos de desempeño de la planta.

### 1.1 Diagrama Entidad-Relación Completo (Mermaid)

```mermaid
erDiagram
    %% ── IDENTIDAD Y RRHH ──────────────────────────────────────────────────
    USER ||--o| WORKER_PROFILE       : "tiene perfil"
    WORKER_PROFILE ||--o{ WORKER_ASSIGNMENT : "se asigna a"
    WORKER_PROFILE ||--o{ WORKER_PERFORMANCE_LOG : "genera logs"
    WORKER_PROFILE ||--o{ SHIFT_ATTENDANCE : "registra asistencia"
    SHIFT ||--o{ SHIFT_ATTENDANCE    : "cubre turno"

    %% ── PRODUCTOS E INVENTARIO ────────────────────────────────────────────
    PRODUCT ||--o{ BILL_OF_MATERIALS : "tiene BOM"
    PRODUCT ||--|| INVENTORY_STOCK   : "lleva stock"
    PRODUCT ||--o{ BOM_ITEM          : "es componente en"
    BILL_OF_MATERIALS ||--|{ BOM_ITEM : "requiere"

    %% ── PRODUCCIÓN ────────────────────────────────────────────────────────
    PRODUCT ||--o{ PRODUCTION_ORDER  : "se fabrica en"
    PRODUCTION_ORDER ||--o{ OPERATION : "tiene operaciones"
    PRODUCTION_LINE ||--o{ PRODUCTION_ORDER : "ejecuta"
    PRODUCTION_LINE ||--o{ WORKER_ASSIGNMENT : "aloja"
    OPERATION ||--o{ TASK            : "desglosa en tareas"
    TASK ||--o{ WORKER_ASSIGNMENT    : "asigna operario"
    TASK ||--o{ WORKER_PERFORMANCE_LOG : "fuente de registro"

    %% ── CALIDAD ───────────────────────────────────────────────────────────
    TASK ||--o{ QUALITY_INSPECTION   : "genera inspección"
    QUALITY_INSPECTION ||--o{ NON_CONFORMITY : "puede tener NC"

    %% ── VENTAS ────────────────────────────────────────────────────────────
    CUSTOMER ||--o{ SALES_ORDER      : "solicita"
    SALES_ORDER ||--|{ SALES_ORDER_ITEM : "contiene"
    PRODUCT ||--o{ SALES_ORDER_ITEM  : "incluido en"
    SALES_ORDER ||--o{ PRODUCTION_ORDER : "genera"

    %% ── COMPRAS ───────────────────────────────────────────────────────────
    SUPPLIER ||--o{ PURCHASE_ORDER   : "recibe"
    PURCHASE_ORDER ||--|{ PURCHASE_ORDER_ITEM : "incluye"
    PRODUCT ||--o{ PURCHASE_ORDER_ITEM : "comprado"

    %% ── FINANZAS ──────────────────────────────────────────────────────────
    COST_CENTER ||--o{ ACCOUNTING_ENTRY : "afecta"
    SALES_ORDER ||--o{ ACCOUNTING_ENTRY : "origina"
    PURCHASE_ORDER ||--o{ ACCOUNTING_ENTRY : "genera"
```

### 1.2 Modelos por Módulo

#### Módulo `users` — Identidad y Operarios
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `User` | `role` (ADMIN/MANAGER/SUPERVISOR/WORKER), `phone_number` | AbstractUser |
| `WorkerProfile` | `worker_code`, `status`, `average_efficiency`, `total_completed_tasks`, `average_defect_rate` | `OneToOneField → User` |

#### Módulo `products` — Catálogo e Inventario
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `Product` | `sku`, `name`, `product_type` (RAW/INT/FIN), `uom`, `cost`, `price` | — |
| `BillOfMaterials` | `version`, `is_active` | `FK → Product` |
| `BOMItem` | `quantity` | `FK → BOM`, `FK → Product (componente)` |
| `InventoryStock` | `quantity_on_hand`, `quantity_reserved`, `safety_stock`, `warehouse_location` | `OneToOne → Product` |

#### Módulo `production` — Planificación de Fabricación
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `ProductionLine` | `name`, `capacity_per_hour`, `is_active` | — |
| `ProductionOrder` | `order_number`, `status`, `quantity_to_produce`, `quantity_produced`, `planned_start`, `planned_end` | `FK → Product`, `FK → ProductionLine` |
| `Operation` | `name`, `sequence_order`, `status`, `estimated_duration_minutes` | `FK → ProductionOrder` |
| `Task` | `name`, `status`, `target_quantity`, `completed_quantity`, `defective_quantity` | `FK → Operation` |
| `WorkerAssignment` | `assigned_at`, `released_at`, `is_active` | `FK → WorkerProfile`, `FK → ProductionLine`, `FK → Task` |

#### Módulo `monitoring` — Ingesta en Tiempo Real
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `WorkerPerformanceLog` | `timestamp`, `quantity_produced`, `defective_quantity`, `execution_time_seconds`, `device_id`, `metadata (JSON)` | `FK → WorkerProfile`, `FK → Task` |

#### Módulo `sales` — Gestión Comercial
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `Customer` | `name`, `tax_id`, `email`, `phone`, `credit_limit`, `is_active` | — |
| `SalesOrder` | `order_number`, `status` (DRAFT/CONFIRMED/SHIPPED/INVOICED/CANCELLED), `order_date`, `delivery_date`, `total_amount` | `FK → Customer`, `FK → User (created_by)` |
| `SalesOrderItem` | `quantity`, `unit_price`, `discount_pct`, `subtotal` | `FK → SalesOrder`, `FK → Product` |
| `CustomerInvoice` | `invoice_number`, `issue_date`, `due_date`, `amount_due`, `amount_paid`, `status` | `FK → SalesOrder` |

#### Módulo `purchases` — Abastecimiento
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `Supplier` | `name`, `tax_id`, `email`, `phone`, `payment_terms_days`, `is_active` | — |
| `PurchaseOrder` | `order_number`, `status` (DRAFT/SENT/PARTIAL/RECEIVED/CANCELLED), `expected_delivery`, `total_amount` | `FK → Supplier`, `FK → User (created_by)` |
| `PurchaseOrderItem` | `quantity_ordered`, `quantity_received`, `unit_cost`, `subtotal` | `FK → PurchaseOrder`, `FK → Product` |
| `GoodsReceipt` | `received_at`, `notes` | `FK → PurchaseOrder`, `FK → User (received_by)` |

#### Módulo `hr` — Recursos Humanos de Planta
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `Shift` | `name` (Mañana/Tarde/Noche), `start_time`, `end_time`, `days_of_week (JSON)` | — |
| `ShiftSchedule` | `effective_from`, `effective_to` | `FK → WorkerProfile`, `FK → Shift` |
| `ShiftAttendance` | `check_in`, `check_out`, `status` (PRESENT/ABSENT/LATE/EARLY_LEAVE), `minutes_worked` | `FK → WorkerProfile`, `FK → Shift` |

#### Módulo `quality` — Control de Calidad
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `QualityInspection` | `inspected_at`, `result` (PASS/FAIL/PENDING), `sample_size`, `defect_count`, `notes` | `FK → Task`, `FK → User (inspector)` |
| `NonConformity` | `description`, `severity` (MINOR/MAJOR/CRITICAL), `root_cause`, `corrective_action`, `status` (OPEN/IN_REVIEW/CLOSED) | `FK → QualityInspection` |

#### Módulo `finance` — Contabilidad Básica
| Modelo | Campos Clave | Relaciones |
|---|---|---|
| `CostCenter` | `code`, `name`, `type` (PRODUCTION/ADMIN/SALES/LOGISTICS), `is_active` | — |
| `AccountingEntry` | `entry_date`, `description`, `debit_amount`, `credit_amount`, `entry_type` (SALE/PURCHASE/PAYROLL/ADJUSTMENT) | `FK → CostCenter`, `nullable FK → SalesOrder`, `nullable FK → PurchaseOrder` |

---

### 1.3 Índices Críticos y Optimización de Base de Datos

La tabla `WorkerPerformanceLog` es el corazón del monitoreo en tiempo real. Su estrategia de indexación determina si el sistema responde en milisegundos o en segundos.

| Tabla | Nombre del índice | Columnas | Justificación |
|---|---|---|---|
| `WorkerPerformanceLog` | `idx_perf_worker_time` | `(worker_id, timestamp)` | Dashboard de operario: historial de las últimas N horas |
| `WorkerPerformanceLog` | `idx_perf_task_time` | `(task_id, timestamp)` | Trazabilidad: todos los logs de una tarea específica |
| `WorkerPerformanceLog` | `idx_perf_time_metrics` | `(timestamp, quantity_produced, defective_quantity)` | Agregaciones globales de planta por rango horario |
| `WorkerAssignment` | `idx_assign_active_worker` | `(is_active, worker_id)` | "¿En qué línea está este operario ahora mismo?" |
| `WorkerAssignment` | `idx_assign_line_active` | `(production_line_id, is_active)` | "¿Cuántos operarios hay en la línea X?" |
| `ProductionOrder` | `idx_order_status_date` | `(status, planned_start)` | Filtro de órdenes activas planificadas por fecha |
| `Product` | `idx_product_sku` | `(sku)` | Búsqueda instantánea al escanear código de barras |
| `SalesOrder` | `idx_sales_status_date` | `(status, order_date)` | Listado de pedidos por estado y rango de fecha |
| `ShiftAttendance` | `idx_attend_worker_date` | `(worker_id, check_in)` | Historial de asistencia por operario y día |

**Regla obligatoria de filtrado por fecha**: Nunca usar `__year`, `__month`, `__day` en campos `DateTimeField` — invalidan los índices B-Tree. Siempre usar rangos explícitos:
```python
# CORRECTO — usa el índice
logs = WorkerPerformanceLog.objects.filter(
    worker_id=worker_id,
    timestamp__gte=shift_start,
    timestamp__lt=shift_end
)
# INCORRECTO — hace table scan
logs = WorkerPerformanceLog.objects.filter(timestamp__date=today)
```

---

## 2. Estructura Completa de Aplicaciones Django

```
erpSistema/                          ← Raíz del proyecto Django
│
├── erpSistema/                      ← Paquete de configuración del proyecto
│   ├── settings.py                  ← DB, Redis, Channels, Auth, Static
│   ├── urls.py                      ← Router principal de URLs HTTP
│   ├── asgi.py                      ← Entrada ASGI (HTTP + WebSocket)
│   ├── wsgi.py                      ← Entrada WSGI (solo HTTP síncrono)
│   ├── routing.py                   ← Rutas WebSocket de Django Channels
│   └── routers.py                   ← Router master/replica de PostgreSQL
│
├── users/                           ← Identidad, autenticación y roles
│   ├── models.py                    ← User (AbstractUser), WorkerProfile
│   ├── serializers.py               ← DRF: UserSerializer, WorkerProfileSerializer
│   ├── views.py                     ← API: login, perfil, lista de operarios
│   ├── urls.py                      ← /api/v1/users/
│   ├── permissions.py               ← IsManager, IsSupervisor, IsWorker
│   └── admin.py
│
├── products/                        ← Catálogo, BOM e inventario
│   ├── models.py                    ← Product, BillOfMaterials, BOMItem, InventoryStock
│   ├── serializers.py               ← ProductSerializer, BOMSerializer, StockSerializer
│   ├── views.py                     ← CRUD productos, consulta de stock, BOM activo
│   ├── urls.py                      ← /api/v1/products/ + /api/v1/inventory/
│   └── admin.py
│
├── production/                      ← Control de órdenes de fabricación
│   ├── models.py                    ← ProductionLine, ProductionOrder, Operation, Task, WorkerAssignment
│   ├── serializers.py
│   ├── views.py                     ← Dashboard de órdenes, detalle de orden, kanban de estado
│   ├── urls.py                      ← /api/v1/production/
│   ├── services.py                  ← Lógica: create_order_from_sales, advance_operation_status
│   └── admin.py
│
├── monitoring/                      ← Monitoreo en tiempo real
│   ├── models.py                    ← WorkerPerformanceLog
│   ├── consumers.py                 ← WorkerPerformanceConsumer (WebSocket)
│   ├── cache_helpers.py             ← get_or_set_live_dashboard_stats, update_worker_live_efficiency
│   ├── serializers.py               ← PerformanceLogSerializer
│   ├── views.py                     ← API snapshot: /api/v1/monitoring/snapshot/
│   └── urls.py
│
├── sales/                           ← Gestión comercial y pedidos de venta
│   ├── models.py                    ← Customer, SalesOrder, SalesOrderItem, CustomerInvoice
│   ├── serializers.py
│   ├── views.py                     ← CRUD pedidos, confirmación, generación de facturas
│   ├── urls.py                      ← /api/v1/sales/
│   ├── services.py                  ← confirm_order (reserva stock + crea ProductionOrder)
│   └── admin.py
│
├── purchases/                       ← Abastecimiento y recepción de mercancía
│   ├── models.py                    ← Supplier, PurchaseOrder, PurchaseOrderItem, GoodsReceipt
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py                      ← /api/v1/purchases/
│   ├── services.py                  ← receive_goods (actualiza InventoryStock al recibir)
│   └── admin.py
│
├── hr/                              ← Turnos y asistencia de planta
│   ├── models.py                    ← Shift, ShiftSchedule, ShiftAttendance
│   ├── serializers.py
│   ├── views.py                     ← Registro de check-in/out, reporte de asistencia
│   ├── urls.py                      ← /api/v1/hr/
│   └── admin.py
│
├── quality/                         ← Control de calidad e inspecciones
│   ├── models.py                    ← QualityInspection, NonConformity
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py                      ← /api/v1/quality/
│   └── admin.py
│
├── finance/                         ← Contabilidad y centros de costo
│   ├── models.py                    ← CostCenter, AccountingEntry
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py                      ← /api/v1/finance/
│   └── admin.py
│
├── templates/                       ← Templates HTML base del frontend
│   ├── base.html                    ← Layout oscuro con sidebar, navbar y zona de contenido
│   ├── dashboard.html               ← Dashboard de monitoreo en tiempo real
│   ├── production/
│   │   ├── orders_list.html
│   │   └── order_detail.html
│   └── sales/
│       └── order_list.html
│
└── static/
    ├── css/
    │   ├── design-tokens.css        ← Variables CSS del sistema de diseño (paleta oscura)
    │   ├── components.css           ← Tarjetas KPI, tablas, badges de estado
    │   └── charts.css               ← Estilos de Chart.js
    ├── js/
    │   ├── ws-client.js             ← Cliente WebSocket con reconexión exponencial
    │   ├── dashboard.js             ← Inicialización del dashboard en tiempo real
    │   └── charts.js                ← Configuración de Chart.js
    └── images/
```

---

## 3. Diseño de API REST

La API sigue el estándar REST con versionado en URL (`/api/v1/`). Todas las respuestas usan JSON. La autenticación usa JWT (django-rest-framework-simplejwt).

### 3.1 Endpoints de Monitoreo (Alta Prioridad)

| Método | Endpoint | Descripción | Acceso |
|---|---|---|---|
| `GET` | `/api/v1/monitoring/snapshot/` | Estado actual de toda la planta (desde Redis) | MANAGER, SUPERVISOR |
| `GET` | `/api/v1/monitoring/workers/live/` | Lista de operarios activos con métricas en tiempo real | MANAGER, SUPERVISOR |
| `GET` | `/api/v1/monitoring/workers/{id}/history/` | Histórico de rendimiento del operario (con rango de fechas) | MANAGER, SUPERVISOR |
| `GET` | `/api/v1/monitoring/reports/daily/` | Reporte consolidado diario de producción | MANAGER |
| `GET` | `/api/v1/monitoring/reports/weekly/` | Reporte semanal de desempeño | MANAGER |
| `POST` | `/api/v1/monitoring/events/` | Ingesta de evento de producción (desde terminales de planta) | WORKER, sistema IoT |

### 3.2 Endpoints de Producción

| Método | Endpoint | Descripción |
|---|---|---|
| `GET/POST` | `/api/v1/production/orders/` | Listar y crear órdenes de producción |
| `GET/PATCH` | `/api/v1/production/orders/{id}/` | Detalle y cambio de estado de orden |
| `GET` | `/api/v1/production/orders/{id}/tasks/` | Tareas de una orden con estado por operario |
| `GET/POST` | `/api/v1/production/lines/` | Líneas de producción disponibles |
| `GET` | `/api/v1/production/lines/{id}/workers/` | Operarios activos en una línea |

### 3.3 Protocolo WebSocket

```
ws://host/ws/monitoring/live/
```

**Mensajes de entrada** (desde terminal de planta o dispositivo IoT):
```json
{
  "type": "performance_event",
  "worker_id": 42,
  "task_id": 892,
  "quantity": 1.0,
  "defects": 0.0,
  "execution_time": 45,
  "device_id": "RFID-LINE-3"
}
```

**Mensajes de salida** (broadcast a supervisores conectados):
```json
{
  "type": "worker_update",
  "data": {
    "worker_id": 42,
    "worker_code": "OP-042",
    "task_id": 892,
    "quantity": 1.0,
    "defects": 0.0,
    "live_efficiency_pct": 94.5,
    "live_produced_today": 128,
    "timestamp": "2026-05-23T10:45:22.341Z"
  }
}
```

**Manejo de reconexión en el cliente** (back-off exponencial):
```javascript
// ws-client.js
const delays = [1000, 2000, 4000, 8000, 16000, 30000];
let attempt = 0;

function connectWS() {
    const ws = new WebSocket('ws://' + location.host + '/ws/monitoring/live/');
    ws.onclose = () => {
        const delay = delays[Math.min(attempt++, delays.length - 1)];
        setTimeout(connectWS, delay);
    };
    ws.onopen = () => {
        attempt = 0;
        // State reconciliation: fetch HTTP snapshot to fill gaps
        fetch('/api/v1/monitoring/snapshot/').then(r => r.json()).then(renderDashboard);
    };
    ws.onmessage = (e) => handleWorkerUpdate(JSON.parse(e.data));
}
```

---

## 4. Estrategia de Caché y Optimización de Consultas

### 4.1 Arquitectura de Caché en Capas

```
┌─────────────────────────────────────────────────────────────┐
│  Capa 1: Redis (memoria)  — latencia <1ms                   │
│  Contadores atómicos, snapshots del dashboard, sesiones WS  │
├─────────────────────────────────────────────────────────────┤
│  Capa 2: PostgreSQL Réplica — latencia ~5-20ms              │
│  Consultas de reportes, historial, análisis comparativos    │
├─────────────────────────────────────────────────────────────┤
│  Capa 3: Vistas Materializadas — latencia ~1ms (precalc.)   │
│  Resúmenes diarios/semanales, métricas históricas del BOM   │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 Claves de Caché Redis Definidas

| Clave Redis | TTL | Contenido | Patrón |
|---|---|---|---|
| `monitoring:dashboard_live_stats` | 5 s | Operarios activos, eficiencia global, throughput horario, tasa de defectos | Cache-Aside |
| `worker:{id}:live_produced` | 5 min | Unidades producidas en el turno actual (contador INCRBY) | Write-Through |
| `worker:{id}:live_defects` | 5 min | Defectos en el turno actual (contador INCRBY) | Write-Through |
| `worker:{id}:live_efficiency` | 30 s | Eficiencia calculada al vuelo del turno actual | Cache-Aside |
| `production:line:{id}:active_workers` | 15 s | Conteo de operarios activos por línea | Cache-Aside |
| `inventory:stock:{product_id}` | 60 s | Stock disponible sin reservar (leído al procesar pedidos) | Cache-Aside |
| `report:daily:{date}` | 1 h | Reporte diario precalculado de producción | Write-Through (Celery) |
| `report:weekly:{week_iso}` | 6 h | Reporte semanal precalculado | Write-Through (Celery) |

### 4.3 Patrones de Caché

**Cache-Aside (dashboard global)**:
La primera vez que el dashboard carga, Redis no tiene datos → se ejecuta la query en la réplica PostgreSQL → resultado se cachea con TTL de 5s → peticiones simultáneas de múltiples supervisores leen del caché sin golpear la DB.

**Write-Through con contadores atómicos (operario individual)**:
Cada evento WebSocket ejecuta `INCRBY worker:{id}:live_produced {quantity}` directamente en Redis. La escritura en PostgreSQL ocurre en segundo plano mediante tarea Celery. El supervisor ve el dato actualizado en <1ms.

**Precalculación por Celery Beat (reportes)**:
```
[Celery Beat, 23:59 cada día]
  → Tarea: aggregate_daily_production_report(date=hoy)
      → Lee de réplica PostgreSQL
      → Serializa el reporte
      → cache.set(f"report:daily:{date}", report_data, ttl=86400)
```

### 4.4 Optimización del ORM

**select_related obligatorio en listados con FK**:
```python
# BIEN
assignments = WorkerAssignment.objects.select_related(
    'worker__user', 'production_line', 'task__operation'
).filter(is_active=True)

# MAL — genera N+1 queries al iterar
assignments = WorkerAssignment.objects.filter(is_active=True)
```

**only() para proyecciones explícitas en el dashboard**:
```python
# Evita traer columnas pesadas (description, metadata) innecesariamente
workers = WorkerProfile.objects.filter(
    status=WorkerProfile.WorkerStatus.ACTIVE
).only('id', 'worker_code', 'average_efficiency', 'user__first_name')
```

**Router Master/Slave en práctica**:
```python
# Las lecturas de reporte usan la réplica automáticamente (via MasterSlaveRouter)
daily_stats = WorkerPerformanceLog.objects.using('replica').filter(
    timestamp__gte=day_start, timestamp__lt=day_end
).aggregate(total=Sum('quantity_produced'), defects=Sum('defective_quantity'))

# Las escrituras transaccionales usan el primary (default)
log = WorkerPerformanceLog.objects.create(worker_id=..., task_id=..., quantity=...)
```

---

## 5. Sistema de Diseño Visual (Frontend)

El sistema sigue la paleta visual de un **dashboard ERP oscuro de alto contraste**, consistente con la referencia de diseño entregada. El objetivo es que supervisores y gerentes puedan leer el estado de producción de un vistazo, incluso en condiciones de iluminación variable de planta.

### 5.1 Design Tokens (Variables CSS)

```css
/* static/css/design-tokens.css */
:root {
    /* ── SUPERFICIES ─────────────────────────────────────── */
    --bg-base:        #0D0D14;   /* Fondo raíz de la app */
    --bg-card:        #171722;   /* Fondo de tarjetas y paneles */
    --bg-elevated:    #1F1F2E;   /* Fondo de modales y dropdowns */
    --bg-subtle:      #252534;   /* Filas alternas de tabla */
    --border-default: #2A2A3C;   /* Bordes de componentes */
    --border-focus:   #4C7CF5;   /* Borde de inputs con foco */

    /* ── TEXTO ───────────────────────────────────────────── */
    --text-primary:   #F4F4F8;   /* Títulos y valores numéricos */
    --text-secondary: #8B8BA0;   /* Labels y subtítulos */
    --text-muted:     #56566A;   /* Metadatos y timestamps */

    /* ── ACENTO PRINCIPAL ────────────────────────────────── */
    --accent-blue:    #4C7CF5;   /* Botones primarios, gráficos */
    --accent-blue-dk: #3A63D4;   /* Hover del acento principal */

    /* ── SEMÁFORO DE ESTADO ──────────────────────────────── */
    --status-green:   #22C55E;   /* Eficiencia > 90% / Completado / Entregado */
    --status-green-bg:#052E16;   /* Fondo de badge verde */
    --status-yellow:  #F59E0B;   /* Eficiencia 70–89% / En camino / Advertencia */
    --status-yellow-bg:#451A00;  /* Fondo de badge amarillo */
    --status-red:     #EF4444;   /* Eficiencia < 70% / Detenido / Error crítico */
    --status-red-bg:  #3B0808;   /* Fondo de badge rojo */
    --status-gray:    #6B7280;   /* Inactivo / Sin datos */
    --status-gray-bg: #1F2937;   /* Fondo de badge gris */

    /* ── GRÁFICOS (Chart.js palette) ─────────────────────── */
    --chart-1: #4C7CF5;          /* Azul — serie principal */
    --chart-2: #22C55E;          /* Verde — meta / target */
    --chart-3: #F59E0B;          /* Amarillo — alerta */
    --chart-4: #F97316;          /* Naranja — cuello de botella */
    --chart-5: #A855F7;          /* Púrpura — comparación período anterior */

    /* ── TIPOGRAFÍA ──────────────────────────────────────── */
    --font-sans:     'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    --font-mono:     'JetBrains Mono', 'Fira Code', monospace;
    --font-size-xs:  0.75rem;    /* 12px */
    --font-size-sm:  0.875rem;   /* 14px */
    --font-size-md:  1rem;       /* 16px */
    --font-size-lg:  1.125rem;   /* 18px */
    --font-size-xl:  1.5rem;     /* 24px */
    --font-size-2xl: 2rem;       /* 32px */

    /* ── ESPACIADO Y FORMA ───────────────────────────────── */
    --radius-sm: 6px;
    --radius-md: 10px;
    --radius-lg: 16px;
    --shadow-card: 0 1px 3px rgba(0,0,0,0.5), 0 1px 2px rgba(0,0,0,0.4);
}
```

### 5.2 Componentes de UI del Dashboard de Monitoreo

#### Layout Principal
```
┌──────────────────────────────────────────────────────────────────┐
│  SIDEBAR (64px)  │              ÁREA DE CONTENIDO                │
│                  │  [Navbar: Saludo + Selector de período]       │
│  ● Dashboard     │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────────────┐│
│  ○ Producción    │  │ KPI  │ │ KPI  │ │ KPI  │ │  Gráfico     ││
│  ○ Pedidos       │  │ card │ │ card │ │ card │ │  de barras   ││
│  ○ Inventario    │  └──────┘ └──────┘ └──────┘ │  (Revenue)   ││
│  ○ Compras       │  ┌────────────────┐ ┌──────┐ └──────────────┘│
│  ○ RRHH          │  │  Live Worker   │ │ Dona │                  │
│  ○ Calidad       │  │  Table (WS)    │ │Chart │                  │
│  ○ Finanzas      │  └────────────────┘ └──────┘                  │
└──────────────────────────────────────────────────────────────────┘
```

#### Tarjeta KPI (KPI Card)
```html
<!-- Estructura de cada tarjeta KPI -->
<div class="kpi-card">
  <div class="kpi-card__header">
    <span class="kpi-card__label">Eficiencia Global</span>
    <button class="kpi-card__expand-btn">↗</button>
  </div>
  <div class="kpi-card__value">94.3<span class="kpi-card__unit">%</span></div>
  <div class="kpi-card__delta kpi-card__delta--positive">
    ▲ 2.1% vs. período anterior
  </div>
  <span class="kpi-card__subtext">Turno actual vs. ayer</span>
</div>
```

Variantes de `kpi-card__delta`: `--positive` (verde), `--negative` (rojo), `--neutral` (gris).

#### Tabla de Operarios en Vivo (Live Worker Table)
Cada fila representa un operario activo y se actualiza via WebSocket sin re-renderizar la tabla completa (se actualiza solo el contenido del `<tr>` con `id="worker-row-{id}"`):

| # | Operario | Línea | Progreso | Eficiencia | Estado |
|---|---|---|---|---|---|
| OP-042 | [avatar] Juan García | Línea 3 | ████░░ 80/100 | 92.4% | 🟢 Activo |
| OP-017 | [avatar] María López | Línea 1 | ██░░░░ 32/100 | 68.1% | 🔴 Lento |

**Reglas de color del badge de estado**:
- Eficiencia $\geq 90\%$ → badge verde (`--status-green`)
- Eficiencia $70\% - 89\%$ → badge amarillo (`--status-yellow`)
- Eficiencia $< 70\%$ → badge rojo (`--status-red`)
- Sin actividad en últimos 10 min → badge gris (`--status-gray`)

#### Gráfico de Tendencia Horaria
```javascript
// charts.js — Configuración base de Chart.js
const chartConfig = {
    type: 'bar',
    data: {
        labels: hoursArray,  // ["06:00","07:00",...,"22:00"]
        datasets: [{
            label: 'Unidades producidas',
            data: productionData,
            backgroundColor: getComputedStyle(document.documentElement)
                .getPropertyValue('--chart-1').trim(),
        }, {
            label: 'Meta por hora',
            data: targetData,
            type: 'line',
            borderColor: getComputedStyle(document.documentElement)
                .getPropertyValue('--chart-2').trim(),
            fill: false,
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { labels: { color: '#8B8BA0' } } },
        scales: {
            x: { ticks: { color: '#56566A' }, grid: { color: '#2A2A3C' } },
            y: { ticks: { color: '#56566A' }, grid: { color: '#2A2A3C' } }
        }
    }
};
```

### 5.3 Componentes Reutilizables del Sistema de Diseño

| Componente | Descripción | Usos |
|---|---|---|
| `StatusBadge` | Pill de estado con color semáforo | Órdenes, tareas, operarios, pedidos |
| `KpiCard` | Número grande + delta + sparkline | Dashboard principal |
| `DataTable` | Tabla con sort, filtro y paginación | Listados ERP (pedidos, órdenes) |
| `ProgressBar` | Barra de progreso `completed/target` | Progreso de tareas por operario |
| `LiveIndicator` | Punto pulsante verde/rojo | Conexión WS activa en el navbar |
| `Sidebar` | Navegación lateral colapsable | Layout global |
| `DateRangePicker` | Selector de período para reportes | Todos los módulos de reporte |
| `ConfirmModal` | Modal de confirmación destructiva | Cancelar orden, eliminar item |

---

## 6. Flujo de Datos End-to-End: Monitoreo en Tiempo Real

```
┌─────────────────┐    HTTP POST /api/v1/monitoring/events/
│ Terminal planta │ ──────────────────────────────────────────►┐
│ (scanner RFID)  │    WS → /ws/monitoring/live/               │
└─────────────────┘                                            │
                                                               ▼
                                              ┌────────────────────────────┐
                                              │    Django ASGI (Daphne)    │
                                              │  WorkerPerformanceConsumer │
                                              └──────────┬─────────────────┘
                                                         │
                              ┌──────────────────────────┼─────────────────────────┐
                              │                          │                         │
                              ▼                          ▼                         ▼
                   ┌─────────────────┐      ┌──────────────────────┐   ┌──────────────────────┐
                   │  PostgreSQL     │      │  Redis               │   │  Channel Layer       │
                   │  (write primary)│      │  INCRBY counters     │   │  group_send() →      │
                   │  INSERT log     │      │  worker:{id}:live_*  │   │  broadcast update    │
                   └─────────────────┘      └──────────────────────┘   └──────────┬───────────┘
                                                                                   │
                                                                                   ▼
                                                              ┌───────────────────────────────────┐
                                                              │  Dashboard del Supervisor (WS)    │
                                                              │  → Actualiza fila del operario    │
                                                              │  → Anima KPI card con nuevo valor │
                                                              └───────────────────────────────────┘
```

---

## 7. Seguridad

### 7.1 Autenticación y Autorización

- **JWT (JSON Web Tokens)** vía `django-rest-framework-simplejwt`. Access token con TTL de 15 min. Refresh token con TTL de 7 días.
- **Permisos granulares por rol**:
  - `IsAdmin`: acceso completo, incluyendo gestión de usuarios y configuración del sistema.
  - `IsManager`: acceso de solo lectura a todos los módulos + creación de reportes.
  - `IsSupervisor`: dashboard de monitoreo, gestión de asignaciones de planta.
  - `IsWorker`: solo puede enviar eventos de producción vía API/WS.
- Los terminales de planta se autentican mediante API Keys rotativas con `scope=production_ingest` (no con JWT de usuario).

### 7.2 Protección de Endpoints

- **CSRF**: habilitado para todas las vistas Django HTML. Exceptuado explícitamente en los endpoints REST API (usa JWT).
- **Rate Limiting**: el endpoint `/api/v1/monitoring/events/` tiene un límite de 60 requests/minuto por IP para proteger contra ingesta abusiva. Usar `djangorestframework-limit`.
- **Validación de entrada**: todos los datos de eventos entrantes deben ser validados por un `Serializer` antes de ser procesados. Nunca pasar datos sin validar al consumer WebSocket.
- **SECRET_KEY**: nunca hardcodeada. Cargada siempre desde variable de entorno `DJANGO_SECRET_KEY`.

### 7.3 Seguridad de Base de Datos

- El usuario de base de datos para la aplicación tiene permisos de solo `SELECT/INSERT/UPDATE/DELETE`. Nunca permisos de `DROP`, `CREATE TABLE` o `SUPERUSER`.
- Las migraciones se ejecutan con un usuario separado de más alto privilegio, solo en el pipeline CI/CD.
- Toda la comunicación con PostgreSQL y Redis usa TLS/SSL en producción.

---

## 8. Patrones de Escalabilidad

### 8.1 Escalamiento Horizontal de la Capa de Aplicación

Los workers Django son **stateless**: no guardan estado en memoria entre requests. Escalan horizontalmente agregando réplicas de pods sin coordinación adicional.

```
               ┌─────────────────────────┐
               │   Load Balancer (ALB)   │
               └────────┬────────────────┘
                  ┌──────┴──────┐
                  ▼             ▼
            [HTTP Pod 1]   [HTTP Pod 2]     ← Gunicorn + Uvicorn workers
                  │             │             (sin estado compartido en app)
                  └──────┬──────┘
                         ▼
                  ┌─────────────────────────┐
                  │  Redis (Channel Layer)  │← Estado de conexiones WS compartido
                  └─────────────────────────┘
```

Los nodos Daphne (WebSocket) también escalan horizontalmente, ya que el estado de los grupos de canales lo mantiene Redis, no Daphne.

### 8.2 Particionamiento de Tablas en PostgreSQL

`WorkerPerformanceLog` crecerá a millones de filas por mes. Configurar particionamiento por rango de tiempo:

```sql
-- DDL (aplicar manualmente tras la primera migración)
ALTER TABLE monitoring_workerperformancelog
    PARTITION BY RANGE (timestamp);

CREATE TABLE monitoring_workerperformancelog_2026_q1
    PARTITION OF monitoring_workerperformancelog
    FOR VALUES FROM ('2026-01-01') TO ('2026-04-01');

-- Crear una nueva partición trimestral antes de que venza la actual (Celery task)
```

### 8.3 Cola de Mensajes para Ingesta Masiva

Si los sensores envían eventos a frecuencia de milisegundos (>1000 inserts/s):

```
[ Evento WS ] → Publicar en RabbitMQ / Kafka
                         │
                         ▼
               [ Celery Worker Pool ]
                  → consume lote de 100 eventos
                  → INSERT batch en PostgreSQL (1 query para 100 eventos)
                  → Actualiza Redis INCRBY
                  → Broadcast resumen cada 1s (no por evento)
```

### 8.4 Vistas Materializadas para Reportes Históricos

```sql
-- Ejecutado por Celery Beat cada medianoche
CREATE MATERIALIZED VIEW mv_daily_production_summary AS
    SELECT
        date_trunc('day', timestamp) AS production_day,
        worker_id,
        SUM(quantity_produced) AS total_produced,
        SUM(defective_quantity) AS total_defects,
        AVG(execution_time_seconds) AS avg_execution_time,
        COUNT(*) AS total_events
    FROM monitoring_workerperformancelog
    GROUP BY 1, 2
WITH DATA;

REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_production_summary;
```

### 8.5 Umbrales de Capacidad Estimados

| Métrica | Arquitectura actual | Con particionamiento + cola |
|---|---|---|
| Eventos/seg ingesta | ~50 | ~5000 |
| Operarios simultáneos en WS | ~200 | ~2000 (con Daphne horizontal) |
| Tiempo de respuesta dashboard | <100ms | <30ms |
| Almacenamiento logs (1 año) | ~5 GB | ~5 GB (con compresión de particiones) |

---

## 9. Deployment e Infraestructura

### 9.1 Topología de Producción (AWS)

```
Internet
   │
   ▼
┌──────────────────────────────────────────────────────────────┐
│  AWS ALB (HTTPS :443)                                        │
│  → Path /ws/* → Target Group: Daphne pods                   │
│  → Path /api/* y /* → Target Group: Gunicorn pods           │
└────────────────────┬────────────────────────────────────────┘
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
┌──────────────────┐   ┌──────────────────┐
│  Gunicorn Pods   │   │  Daphne Pods     │
│  (HTTP / REST)   │   │  (WebSocket)     │
│  x2–4 réplicas  │   │  x2–4 réplicas  │
│  ECS Fargate     │   │  ECS Fargate     │
└────────┬─────────┘   └────────┬─────────┘
         │                      │
         └──────────┬───────────┘
                    ▼
         ┌──────────────────────────┐
         │  Redis (ElastiCache)     │
         │  Cluster Mode: ON        │
         │  Usos: Channel Layer +   │
         │         Caché de app     │
         └──────────────────────────┘
                    │
         ┌──────────┴──────────────┐
         ▼                         ▼
┌──────────────────┐     ┌──────────────────────┐
│  RDS PostgreSQL  │────►│  RDS Read Replica     │
│  Primary (Write) │     │  (Replica - Read)     │
│  Multi-AZ: ON    │     │  para reportes        │
└──────────────────┘     └──────────────────────┘
         │
         ▼
┌──────────────────┐
│  PgBouncer       │  ← Pool de conexiones frente a PostgreSQL
│  (pool de conn.) │
└──────────────────┘
```

### 9.2 Variables de Entorno Requeridas

```bash
# Obligatorias en producción
DJANGO_SECRET_KEY=<clave-aleatoria-256-bits>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=erp.miempresa.com

# Base de datos
USE_POSTGRES=True
DB_NAME=jorge_erp_db
DB_USER=erp_app_user
DB_PASSWORD=<secreto>
DB_HOST=db-primary.internal
DB_REPLICA_HOST=db-replica.internal

# Redis
USE_REDIS=True
REDIS_URL=redis://redis.internal:6379/1

# Celery
CELERY_BROKER_URL=amqp://user:pass@rabbitmq.internal:5672/erp_vhost
CELERY_RESULT_BACKEND=redis://redis.internal:6379/2

# Email (notificaciones de alertas críticas)
EMAIL_HOST=smtp.ses.amazonaws.com
EMAIL_PORT=587
DEFAULT_FROM_EMAIL=erp@miempresa.com
```

### 9.3 Stack Tecnológico Completo

| Categoría | Tecnología | Justificación |
|---|---|---|
| Framework web | **Django 5.x + DRF** | ORM maduro, admin integrado, ecosystem ERP |
| Tiempo real | **Django Channels + Daphne** | WebSockets ASGI nativos en Django |
| Base de datos | **PostgreSQL 16** | ACID, particionamiento, vistas materializadas |
| Caché / canales | **Redis 7** | <1ms latencia, INCRBY atómico, pub/sub |
| Cola de tareas | **Celery + Redis/RabbitMQ** | Tareas asíncronas y reportes diferidos |
| Servidor HTTP | **Gunicorn + Uvicorn workers** | Alto throughput para requests síncronos |
| Pool de conexiones DB | **PgBouncer** | Reciclaje de conexiones en entornos async |
| Contenedores | **Docker + Docker Compose** (dev) / **ECS Fargate** (prod) | Despliegue reproducible |
| Monitoreo de app | **Sentry** | Rastreo de excepciones en tiempo real |
| Monitoreo infra | **Prometheus + Grafana** | Métricas de CPU, Redis, latencia de queries |
| Frontend charts | **Chart.js** | Liviano, configurable con tokens CSS |
| Autenticación | **JWT (simplejwt)** | Stateless, compatible con SPA y terminales IoT |

### 9.4 Pipeline CI/CD

```
┌──────────────────────────────────────────────────────────────────┐
│  GitHub Actions / GitLab CI                                       │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  on: push to main                                                  │
│                                                                    │
│  1. lint         → ruff check . + black --check .                 │
│  2. test         → pytest --cov=. (umbral: 80% cobertura)         │
│  3. security     → bandit -r . (OWASP checks)                     │
│  4. build        → docker build -t erp-jorge:$SHA .               │
│  5. push         → ECR push erp-jorge:$SHA + :latest               │
│  6. migrate      → python manage.py migrate --run-syncdb (staging) │
│  7. deploy       → ecs update-service --force-new-deployment       │
│  8. smoke test   → curl /api/v1/monitoring/snapshot/ → HTTP 200   │
│                                                                    │
└──────────────────────────────────────────────────────────────────┘
```

### 9.5 Configuración de Celery Beat (Tareas Programadas)

```python
# settings.py — CELERY_BEAT_SCHEDULE
CELERY_BEAT_SCHEDULE = {
    # Actualizar métricas denormalizadas en WorkerProfile (cada hora)
    'update-worker-aggregate-metrics': {
        'task': 'monitoring.tasks.update_all_worker_aggregate_metrics',
        'schedule': crontab(minute=0),  # cada hora en punto
    },
    # Precalcular reporte diario (medianoche)
    'generate-daily-production-report': {
        'task': 'monitoring.tasks.generate_daily_report',
        'schedule': crontab(hour=0, minute=5),
    },
    # Refrescar vista materializada de producción (cada 30 min)
    'refresh-mv-daily-production': {
        'task': 'monitoring.tasks.refresh_materialized_view',
        'schedule': crontab(minute='*/30'),
    },
    # Purgar logs de Redis de operarios inactivos >24h (cada noche)
    'purge-stale-redis-worker-keys': {
        'task': 'monitoring.tasks.purge_stale_worker_cache',
        'schedule': crontab(hour=3, minute=0),
    },
}
```

---

## 10. Guía de Implementación por Fases

| Fase | Módulos | Objetivo | Duración estimada |
|---|---|---|---|
| **Fase 1 — Core** | `users`, `products`, `production` | ERP base: catálogo, BOM, órdenes de fabricación | 4–6 semanas |
| **Fase 2 — Monitoreo** | `monitoring` (WS + Redis) | Dashboard en tiempo real, ingesta de eventos IoT | 3–4 semanas |
| **Fase 3 — Comercial** | `sales`, `purchases` | Pedidos de venta y compras que disparan órdenes de producción | 3–4 semanas |
| **Fase 4 — Operaciones** | `hr`, `quality` | Turnos, asistencia, inspecciones y no conformidades | 2–3 semanas |
| **Fase 5 — Finanzas** | `finance` | Centros de costo y contabilidad básica integrada | 2–3 semanas |
| **Fase 6 — Escala** | Infraestructura | Particionamiento, Celery workers, Kubernetes, Grafana | Continuo |

La arquitectura de módulos aislados permite implementar las fases de forma completamente independiente sin refactoring entre ellas.
