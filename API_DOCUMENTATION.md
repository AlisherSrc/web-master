# 🌌 Celestial Classifier — REST API Documentation

Comprehensive REST API reference for the **Celestial Classifier** relational database and FastAPI backend.

Interactive OpenAPI documentation is automatically served by FastAPI:
* **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
* **OpenAPI Specification (JSON):** [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json)

---

## 🧭 Overview & Architecture

* **Base URL:** `http://localhost:8000`
* **Framework:** FastAPI (Python 3.12+) + Pydantic v2 request/response validation
* **Database & ORM:** PostgreSQL 16 + SQLAlchemy 2.0 ORM (`psycopg[binary]`)
* **Transport:** HTTP / JSON (`multipart/form-data` for image upload on `POST /api/classify`)
* **Container Network:** `celestial-net` bridge network (`backend` connects to PostgreSQL at `db:5432`)

---

## 🗄️ Data Models & Relationships

The relational database contains **4 related entities** connected by **3 One-to-Many relationships**:

```
┌──────────────────┐         1 : N         ┌────────────────────────┐         1 : N         ┌──────────────────────┐
│    categories    │ ────────────────────▶ │    classifications     │ ────────────────────▶ │  observation_notes   │
├──────────────────┤                       ├────────────────────────┤                       ├──────────────────────┤
│ PK slug          │                       │ PK id                  │                       │ PK id                │
│    label         │                       │ FK category            │                       │ FK classification_id │
│    description   │                       │ FK observatory_id      │◀────────┐             │    author_name       │
│    is_celestial  │                       │    original_name       │         │             │    note_type         │
│    sort_order    │                       │    mime_type           │         │ 1 : N       │    content           │
└──────────────────┘                       │    image_size          │         │             │    is_verified       │
                                           │    image_data (BYTEA)  │         │             │    created_at        │
                                           │    confidence          │  ┌──────┴──────────┐  │    updated_at        │
                                           │    object_name         │  │  observatories  │  └──────────────────────┘
                                           │    description         │  ├─────────────────┤
                                           │    visual_features     │  │ PK id           │
                                           │    fun_fact            │  │ UQ code         │
                                           │    model_used          │  │    name         │
                                           │    created_at          │  │    location     │
                                           └────────────────────────┘  │    observatory_type
                                                                       │    aperture_meters
                                                                       │    description  │
                                                                       │    created_at   │
                                                                       └─────────────────┘
```

### Relationships Summary
1. **`Category` (1) → `Classification` (N):** `classifications.category` references `categories.slug` (`ON DELETE RESTRICT`). Every observation belongs to a valid taxonomy category.
2. **`Observatory` (1) → `Classification` (N):** `classifications.observatory_id` references `observatories.id` (`ON DELETE SET NULL`). One observatory can capture many observations; deleting an observatory preserves historical observations with `observatory_id = null`.
3. **`Classification` (1) → `ObservationNote` (N):** `observation_notes.classification_id` references `classifications.id` (`ON DELETE CASCADE`). Astronomers can attach multiple peer-review, correction, or spectroscopy notes to a classification; deleting a classification cascades deletion to all its notes.

---

## ⚠️ Standard HTTP Status & Error Responses

| Status Code | Meaning | Typical Cause |
| :--- | :--- | :--- |
| `200 OK` | Request succeeded | Successful `GET`, `PUT`, or `PATCH` |
| `201 Created` | Resource created | Successful `POST` |
| `204 No Content` | Resource deleted | Successful `DELETE` (empty body) |
| `400 Bad Request` | Semantic validation failure | Unknown category slug, empty file upload, empty `PATCH` payload |
| `404 Not Found` | Resource missing | Category, observatory, classification, or note ID does not exist |
| `409 Conflict` | Uniqueness violation | Duplicate observatory `code` |
| `413 Payload Too Large` | File size exceeded | Uploaded image exceeds `MAX_UPLOAD_MB` |
| `415 Unsupported Media Type` | Unsupported file format | Non-JPEG/PNG/WEBP payload uploaded to `/api/classify` |
| `422 Unprocessable Entity` | Schema validation failed | Missing required fields, invalid enum value, confidence outside `[0, 1]`, negative aperture |
| `502` / `503` | Upstream / DB error | Database unavailable or Gemini upstream error |

Error payload format (`400`, `404`, `409`, `413`, `415`):
```json
{
  "detail": "Classification #999 not found."
}
```

Validation error format (`422`):
```json
{
  "detail": [
    {
      "type": "less_than_equal",
      "loc": ["body", "confidence"],
      "msg": "Input should be less than or equal to 1",
      "input": 1.75
    }
  ]
}
```

---

## 📋 Endpoint Index (26 Endpoints)

| # | Method | Endpoint | Category | Description | Success |
| :-: | :--- | :--- | :--- | :--- | :---: |
| 1 | `GET` | `/api/health` | System | System health, DB status, active classifier | `200` |
| 2 | `GET` | `/api/stats` | Analytics | Aggregate metrics across all 4 entities | `200` |
| 3 | `GET` | `/api/categories` | Categories | List all 14 categories with observation counts | `200` |
| 4 | `GET` | `/api/categories/{slug}` | Categories | Get a single category by slug | `200` |
| 5 | `GET` | `/api/categories/{slug}/classifications` | **Related** | List classifications belonging to a category | `200` |
| 6 | `GET` | `/api/observatories` | Observatories | List observatories (filter by type / search) | `200` |
| 7 | `POST` | `/api/observatories` | Observatories | Register a new observatory | `201` |
| 8 | `GET` | `/api/observatories/{id}` | Observatories | Get observatory details by ID | `200` |
| 9 | `PUT` | `/api/observatories/{id}` | Observatories | Full replacement of observatory attributes | `200` |
| 10 | `PATCH` | `/api/observatories/{id}` | Observatories | Partial update of observatory attributes | `200` |
| 11 | `DELETE` | `/api/observatories/{id}` | Observatories | Delete observatory (`observatory_id` set to `null`) | `204` |
| 12 | `GET` | `/api/observatories/{id}/classifications` | **Related** | List classifications captured by an observatory | `200` |
| 13 | `POST` | `/api/observatories/{id}/classifications` | **Related** | Create a classification directly under an observatory | `201` |
| 14 | `POST` | `/api/classify` | Classifications | Upload image (`multipart`), classify & persist | `201` |
| 15 | `POST` | `/api/classifications` | Classifications | Create observation via JSON | `201` |
| 16 | `GET` | `/api/classifications` | Classifications | List paginated & filterable classifications | `200` |
| 17 | `GET` | `/api/classifications/{id}` | Classifications | Get observation detail with observatory & notes | `200` |
| 18 | `GET` | `/api/classifications/{id}/image` | Classifications | Stream raw image bytes (`BYTEA`) | `200` |
| 19 | `PUT` | `/api/classifications/{id}` | Classifications | Full replacement of observation attributes | `200` |
| 20 | `PATCH` | `/api/classifications/{id}` | Classifications | Partial update of observation attributes | `200` |
| 21 | `DELETE` | `/api/classifications/{id}` | Classifications | Delete observation (cascades to child notes) | `204` |
| 22 | `GET` | `/api/classifications/{id}/notes` | **Related** | List peer-review notes for a classification | `200` |
| 23 | `POST` | `/api/classifications/{id}/notes` | **Related** | Attach a new note to a classification | `201` |
| 24 | `GET` | `/api/notes/{note_id}` | Notes | Get a single observation note by ID | `200` |
| 25 | `PATCH` | `/api/notes/{note_id}` | Notes | Partially update a note | `200` |
| 26 | `DELETE` | `/api/notes/{note_id}` | Notes | Delete a note | `204` |

---

## 🛠️ Detailed Endpoint Reference

### 1. System Health Check
`GET /api/health`

Verifies backend liveness and PostgreSQL connectivity.

* **Parameters:** None
* **Expected Response (`200 OK` / `503 Service Unavailable`):**
```json
{
  "status": "ok",
  "database": "up",
  "classifier_mode": "mock",
  "model": "mock-classifier",
  "max_upload_mb": 5
}
```
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/health
```

---

### 2. Aggregate Observatory Statistics
`GET /api/stats`

Computes real-time SQL aggregations across `categories`, `observatories`, `classifications`, and `observation_notes`.

* **Parameters:** None
* **Expected Response (`200 OK`):**
```json
{
  "total": 4,
  "celestial": 4,
  "not_celestial": 0,
  "total_observatories": 6,
  "total_notes": 5,
  "avg_confidence": 0.97975,
  "last_classified_at": "2026-11-30T07:30:00Z",
  "by_category": [
    {
      "slug": "black_hole",
      "label": "Black Hole",
      "is_celestial": true,
      "count": 1,
      "avg_confidence": 0.978
    }
  ],
  "by_observatory": [
    {
      "id": 1,
      "code": "JWST",
      "name": "James Webb Space Telescope",
      "observatory_type": "space",
      "count": 1,
      "avg_confidence": 0.992
    }
  ]
}
```
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/stats
```

---

### 3. List All Categories
`GET /api/categories`

Lists all 14 classification categories along with the number of observations in each.

* **Query Parameters:**
  * `is_celestial` *(boolean, optional)*: Filter to only celestial (`true`) or non-celestial (`false`) categories.
* **Expected Response (`200 OK`):**
```json
[
  {
    "slug": "galaxy",
    "label": "Galaxy",
    "description": "A gravitationally bound system of billions of stars, gas and dust...",
    "is_celestial": true,
    "classification_count": 1
  }
]
```
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/categories?is_celestial=true"
```

---

### 4. Get Single Category by Slug
`GET /api/categories/{slug}`

* **Path Parameters:** `slug` *(string, required)* — e.g. `galaxy`, `nebula`, `black_hole`.
* **Expected Response (`200 OK`):** Single `CategoryOut` JSON object.
* **Errors:** `404 Not Found` if slug does not exist.
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/categories/galaxy
```

---

### 5. List Classifications by Category *(Related Data)*
`GET /api/categories/{slug}/classifications`

Returns paginated classifications belonging to the specified category.

* **Path Parameters:** `slug` *(string, required)*
* **Query Parameters:**
  * `observatory_id` *(int, optional, > 0)* — further filter by capturing observatory
  * `limit` *(int, default `12`, 1–100)*
  * `offset` *(int, default `0`, ≥ 0)*
* **Expected Response (`200 OK`):** `ClassificationPage` JSON object (`{ items, total, limit, offset }`).
* **Errors:** `404 Not Found` if `slug` does not exist.
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/categories/galaxy/classifications?limit=10&offset=0"
```

---

### 6. List Observatories
`GET /api/observatories`

Returns all registered observatories and their captured observation counts.

* **Query Parameters:**
  * `observatory_type` *(enum, optional)*: `space` | `ground` | `radio` | `amateur`
  * `search` *(string, optional, 1–100 chars)*: Case-insensitive substring filter on `name`, `code`, or `location`
* **Expected Response (`200 OK`):**
```json
[
  {
    "id": 1,
    "code": "JWST",
    "name": "James Webb Space Telescope",
    "location": "Sun-Earth L2 Lagrange Point",
    "observatory_type": "space",
    "aperture_meters": 6.5,
    "description": "Infrared space observatory optimized for deep-field cosmology...",
    "created_at": "2026-11-30T07:00:00Z",
    "classification_count": 1
  }
]
```
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/observatories?observatory_type=space"
```

---

### 7. Create Observatory
`POST /api/observatories`

Registers a new observatory in PostgreSQL.

* **Request Body (`application/json`):**
  * `code` *(string, required, 2–32 chars, `^[A-Za-z0-9_-]+$`, auto-uppercased, unique)*
  * `name` *(string, required, 2–150 chars)*
  * `location` *(string, required, 2–200 chars)*
  * `observatory_type` *(enum, required: `space` | `ground` | `radio` | `amateur`)*
  * `aperture_meters` *(float, optional, `0 < x <= 1000`)*
  * `description` *(string, optional, max 2000 chars)*
```json
{
  "code": "KECK",
  "name": "W. M. Keck Observatory",
  "location": "Mauna Kea, Hawaii, USA",
  "observatory_type": "ground",
  "aperture_meters": 10.0,
  "description": "Twin 10-meter optical and near-infrared telescopes."
}
```
* **Expected Response (`201 Created`):** Created `ObservatoryOut` object.
* **Errors:** `409 Conflict` (duplicate `code`), `422 Unprocessable Entity` (validation error).
* **Example cURL:**
```bash
curl -X POST http://localhost:8000/api/observatories \
  -H "Content-Type: application/json" \
  -d '{"code":"KECK","name":"W. M. Keck Observatory","location":"Mauna Kea, Hawaii, USA","observatory_type":"ground","aperture_meters":10.0}'
```

---

### 8. Get Observatory by ID
`GET /api/observatories/{observatory_id}`

* **Path Parameters:** `observatory_id` *(int, required)*
* **Expected Response (`200 OK`):** Single `ObservatoryOut` JSON object.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/observatories/1
```

---

### 9. Replace Observatory
`PUT /api/observatories/{observatory_id}`

Fully replaces an observatory's attributes.

* **Path Parameters:** `observatory_id` *(int, required)*
* **Request Body (`application/json`):** Same required schema as `POST /api/observatories`.
* **Expected Response (`200 OK`):** Updated `ObservatoryOut` object.
* **Errors:** `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.
* **Example cURL:**
```bash
curl -X PUT http://localhost:8000/api/observatories/7 \
  -H "Content-Type: application/json" \
  -d '{"code":"KECK1","name":"Keck I Telescope","location":"Mauna Kea Summit, Hawaii","observatory_type":"ground","aperture_meters":10.0}'
```

---

### 10. Partially Update Observatory
`PATCH /api/observatories/{observatory_id}`

Updates only the fields included in the JSON body.

* **Path Parameters:** `observatory_id` *(int, required)*
* **Request Body (`application/json`):** Any subset of `code`, `name`, `location`, `observatory_type`, `aperture_meters`, `description`.
```json
{
  "description": "Upgraded with laser guide star adaptive optics."
}
```
* **Expected Response (`200 OK`):** Updated `ObservatoryOut` object.
* **Errors:** `400 Bad Request` (empty body or null required field), `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.
* **Example cURL:**
```bash
curl -X PATCH http://localhost:8000/api/observatories/7 \
  -H "Content-Type: application/json" \
  -d '{"description":"Upgraded with laser guide star adaptive optics."}'
```

---

### 11. Delete Observatory
`DELETE /api/observatories/{observatory_id}`

Deletes an observatory. Existing classifications linked to it are preserved with `observatory_id = null` (`ON DELETE SET NULL`).

* **Path Parameters:** `observatory_id` *(int, required)*
* **Expected Response (`204 No Content`):** Empty body.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X DELETE http://localhost:8000/api/observatories/7
```

---

### 12. List Classifications by Observatory *(Related Data)*
`GET /api/observatories/{observatory_id}/classifications`

Returns paginated classifications captured by the specified observatory.

* **Path Parameters:** `observatory_id` *(int, required)*
* **Query Parameters:** `category` *(string, optional)*, `limit` *(int, 1–100, default 12)*, `offset` *(int, ≥ 0, default 0)*
* **Expected Response (`200 OK`):** `ClassificationPage` JSON object.
* **Errors:** `404 Not Found` if observatory does not exist.
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/observatories/1/classifications?limit=10"
```

---

### 13. Create Classification Under Observatory *(Related Data)*
`POST /api/observatories/{observatory_id}/classifications`

Creates a new classification record automatically linked to `{observatory_id}`.

* **Path Parameters:** `observatory_id` *(int, required)*
* **Request Body (`application/json`):**
```json
{
  "category": "quasar",
  "object_name": "3C 273 Quasar",
  "description": "Optically luminous quasar in Virgo.",
  "fun_fact": "First quasar ever identified in 1963.",
  "confidence": 0.965,
  "visual_features": ["bright point core", "relativistic jet"],
  "original_name": "3c273_capture.jpg"
}
```
* **Expected Response (`201 Created`):** Created `ClassificationOut` object with `observatory_id` and `observatory` populated.
* **Errors:** `400 Bad Request` (unknown category), `404 Not Found` (missing observatory), `422 Unprocessable Entity`.
* **Example cURL:**
```bash
curl -X POST http://localhost:8000/api/observatories/1/classifications \
  -H "Content-Type: application/json" \
  -d '{"category":"quasar","object_name":"3C 273 Quasar","confidence":0.965}'
```

---

### 14. Classify Image Upload
`POST /api/classify`

Uploads an image (`multipart/form-data`), sniffs true MIME type from magic bytes, runs Gemini AI (or offline mock fallback), and persists metadata + binary image in PostgreSQL.

* **Form Fields (`multipart/form-data`):**
  * `file` *(binary, required)* — JPEG, PNG, or WEBP image (max `MAX_UPLOAD_MB`)
  * `observatory_id` *(integer, optional, > 0)* — Observatory that captured the image
* **Expected Response (`201 Created`):** `ClassificationOut` JSON object.
* **Errors:** `400 Bad Request` (empty file), `404 Not Found` (invalid `observatory_id`), `413 Payload Too Large`, `415 Unsupported Media Type`, `502`/`503` (AI upstream error).
* **Example cURL:**
```bash
curl -X POST http://localhost:8000/api/classify \
  -F "file=@sample_images/galaxy.jpg" \
  -F "observatory_id=1"
```

---

### 15. Create Classification via JSON
`POST /api/classifications`

Creates a classification record directly via JSON.

* **Request Body (`application/json`):**
  * `category` *(string, required)* — Must match an existing category slug
  * `observatory_id` *(int, optional, > 0)* — Optional FK to `observatories.id`
  * `object_name` *(string, optional, max 200)*
  * `description` *(string, optional, max 2000)*
  * `fun_fact` *(string, optional, max 1000)*
  * `confidence` *(float, default `1.0`, range `0.0–1.0`)*
  * `visual_features` *(list[str], default `[]`, max 6 items, max 120 chars each)*
  * `original_name` *(string, default `"manual_observation.jpg"`, 1–255 chars)*
```json
{
  "category": "nebula",
  "observatory_id": 1,
  "object_name": "Carina Nebula (NGC 3372)",
  "description": "A massive diffuse nebula containing stellar nurseries.",
  "fun_fact": "Hosts Eta Carinae, a luminous hypergiant star system.",
  "confidence": 0.985,
  "visual_features": ["ionized hydrogen", "stellar winds", "dark pillars"],
  "original_name": "carina_survey.jpg"
}
```
* **Expected Response (`201 Created`):**
```json
{
  "id": 5,
  "original_name": "carina_survey.jpg",
  "mime_type": "image/png",
  "image_size": 70,
  "image_url": "/api/classifications/5/image",
  "category": "nebula",
  "category_label": "Nebula",
  "is_celestial": true,
  "observatory_id": 1,
  "observatory": {
    "id": 1,
    "code": "JWST",
    "name": "James Webb Space Telescope",
    "observatory_type": "space"
  },
  "confidence": 0.985,
  "object_name": "Carina Nebula (NGC 3372)",
  "description": "A massive diffuse nebula containing stellar nurseries.",
  "visual_features": ["ionized hydrogen", "stellar winds", "dark pillars"],
  "fun_fact": "Hosts Eta Carinae, a luminous hypergiant star system.",
  "model_used": "manual_entry",
  "notes_count": 0,
  "created_at": "2026-11-30T07:45:00Z"
}
```
* **Errors:** `400 Bad Request` (invalid category), `404 Not Found` (invalid `observatory_id`), `422 Unprocessable Entity`.

---

### 16. List Classifications (Paginated & Filterable)
`GET /api/classifications`

Returns paginated classifications ordered newest first (`image_data` is SQL-deferred for speed).

* **Query Parameters:**
  * `category` *(string, optional)* — Filter by category slug
  * `observatory_id` *(int, optional, > 0)* — Filter by observatory ID
  * `is_celestial` *(bool, optional)* — Filter by celestial vs non-celestial
  * `min_confidence` *(float, optional, `0.0–1.0`)* — Minimum confidence score
  * `limit` *(int, default `12`, `1–100`)*
  * `offset` *(int, default `0`, `>= 0`)*
* **Expected Response (`200 OK`):**
```json
{
  "items": [ { "...": "ClassificationOut" } ],
  "total": 4,
  "limit": 12,
  "offset": 0
}
```
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/classifications?category=galaxy&min_confidence=0.9&limit=10&offset=0"
```

---

### 17. Get Classification Detail by ID
`GET /api/classifications/{classification_id}`

Returns full observation metadata including nested `observatory` summary and all associated `notes`.

* **Path Parameters:** `classification_id` *(int, required)*
* **Expected Response (`200 OK`):** `ClassificationDetailOut` JSON object (same fields as `ClassificationOut` plus `"notes": [...]`).
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/classifications/1
```

---

### 18. Stream Classification Image
`GET /api/classifications/{classification_id}/image`

Streams raw image binary stored in PostgreSQL `BYTEA`.

* **Path Parameters:** `classification_id` *(int, required)*
* **Expected Response (`200 OK`):** Raw binary response with `Content-Type: image/jpeg | image/png | image/webp` and `Cache-Control: public, max-age=86400, immutable`.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/classifications/1/image --output observation.png
```

---

### 19. Replace Classification
`PUT /api/classifications/{classification_id}`

Fully replaces editable classification attributes (`category` and `confidence` are required; omitted optional fields reset to `null` / `[]`).

* **Path Parameters:** `classification_id` *(int, required)*
* **Request Body (`application/json`):**
```json
{
  "category": "galaxy",
  "observatory_id": 2,
  "object_name": "Andromeda Galaxy (M31 / NGC 224)",
  "description": "Barred spiral galaxy approximately 2.5 million light-years from Earth.",
  "confidence": 0.99,
  "visual_features": ["spiral arms", "dust lanes"],
  "fun_fact": "Contains roughly one trillion stars."
}
```
* **Expected Response (`200 OK`):** Updated `ClassificationOut` object.
* **Errors:** `400 Bad Request` (invalid category), `404 Not Found` (missing classification or observatory), `422 Unprocessable Entity`.

---

### 20. Partially Update Classification
`PATCH /api/classifications/{classification_id}`

Updates only the fields supplied in the request body. Passing `"observatory_id": null` explicitly unlinks the observatory.

* **Path Parameters:** `classification_id` *(int, required)*
* **Request Body (`application/json`):** Any subset of `category`, `observatory_id`, `object_name`, `description`, `fun_fact`, `confidence`, `visual_features`.
```json
{
  "object_name": "Andromeda Galaxy (M31) - Verified",
  "confidence": 0.995
}
```
* **Expected Response (`200 OK`):** Updated `ClassificationOut` object.
* **Errors:** `400 Bad Request` (empty body, invalid category, or null required field), `404 Not Found`, `422 Unprocessable Entity`.

---

### 21. Delete Classification
`DELETE /api/classifications/{classification_id}`

Permanently deletes the classification, its stored image binary, and all attached `observation_notes` (`ON DELETE CASCADE`).

* **Path Parameters:** `classification_id` *(int, required)*
* **Expected Response (`204 No Content`):** Empty body.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X DELETE http://localhost:8000/api/classifications/5
```

---

### 22. List Notes for a Classification *(Related Data)*
`GET /api/classifications/{classification_id}/notes`

Lists all research/peer-review notes attached to a classification, ordered newest first.

* **Path Parameters:** `classification_id` *(int, required)*
* **Query Parameters:**
  * `note_type` *(enum, optional)*: `comment` | `verification` | `correction` | `spectroscopy`
  * `is_verified` *(boolean, optional)*: Filter by peer-verification status
* **Expected Response (`200 OK`):**
```json
[
  {
    "id": 1,
    "classification_id": 1,
    "author_name": "Dr. Elena Rostova",
    "note_type": "verification",
    "content": "Confirmed M31 morphology and satellite dwarf galaxies M32 and M110.",
    "is_verified": true,
    "created_at": "2026-11-30T07:05:00Z",
    "updated_at": "2026-11-30T07:05:00Z"
  }
]
```
* **Errors:** `404 Not Found` if classification does not exist.
* **Example cURL:**
```bash
curl -X GET "http://localhost:8000/api/classifications/1/notes?is_verified=true"
```

---

### 23. Add Note to a Classification *(Related Data)*
`POST /api/classifications/{classification_id}/notes`

Creates a new peer-review or research note linked to `{classification_id}`.

* **Path Parameters:** `classification_id` *(int, required)*
* **Request Body (`application/json`):**
  * `author_name` *(string, required, 2–120 chars)*
  * `note_type` *(enum, default `"comment"`: `comment` | `verification` | `correction` | `spectroscopy`)*
  * `content` *(string, required, 3–2000 chars)*
  * `is_verified` *(boolean, default `false`)*
```json
{
  "author_name": "Dr. Elena Rostova",
  "note_type": "spectroscopy",
  "content": "Blueshift radial velocity measured at -301 km/s.",
  "is_verified": true
}
```
* **Expected Response (`201 Created`):** Created `ObservationNoteOut` object.
* **Errors:** `404 Not Found` (missing classification), `422 Unprocessable Entity`.
* **Example cURL:**
```bash
curl -X POST http://localhost:8000/api/classifications/1/notes \
  -H "Content-Type: application/json" \
  -d '{"author_name":"Dr. Elena Rostova","note_type":"verification","content":"Confirmed spiral arm alignment.","is_verified":true}'
```

---

### 24. Get Single Note by ID
`GET /api/notes/{note_id}`

* **Path Parameters:** `note_id` *(int, required)*
* **Expected Response (`200 OK`):** Single `ObservationNoteOut` object.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X GET http://localhost:8000/api/notes/1
```

---

### 25. Partially Update Note
`PATCH /api/notes/{note_id}`

Updates any subset of `author_name`, `note_type`, `content`, `is_verified` and refreshes `updated_at`.

* **Path Parameters:** `note_id` *(int, required)*
* **Request Body (`application/json`):**
```json
{
  "note_type": "verification",
  "is_verified": true
}
```
* **Expected Response (`200 OK`):** Updated `ObservationNoteOut` object.
* **Errors:** `400 Bad Request` (empty body or null field), `404 Not Found`, `422 Unprocessable Entity`.
* **Example cURL:**
```bash
curl -X PATCH http://localhost:8000/api/notes/1 \
  -H "Content-Type: application/json" \
  -d '{"is_verified":true}'
```

---

### 26. Delete Note
`DELETE /api/notes/{note_id}`

Permanently deletes an observation note.

* **Path Parameters:** `note_id` *(int, required)*
* **Expected Response (`204 No Content`):** Empty body.
* **Errors:** `404 Not Found`.
* **Example cURL:**
```bash
curl -X DELETE http://localhost:8000/api/notes/1
```
