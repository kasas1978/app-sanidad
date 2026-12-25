# App «Cuadro médico Adeslas ISFAS»

PWA estática (sin build ni dependencias) que muestra el cuadro médico de Adeslas para ISFAS por provincia,
hecha a partir de los PDF «Catálogo de Servicios 2026». No oficial. Publicada con GitHub Pages
(`CNAME`). Todo en español.

## Reglas comunes (iguales en todos los repositorios; 25/12/2026)

### Cómo trabajar
- Responde en español, directo y sin tecnicismos. Sin preámbulos, sin contar los pasos y sin resumen final: solo el resultado y las dudas.
- Lee antes de escribir y no releas lo que no ha cambiado.
- Edita solo lo que cambia; no reescribas archivos enteros ni repitas código sin cambios.
- No decidas por tu cuenta: pregunta antes y da todas las opciones de una vez, con pros y contras.
- Si ves un error, un riesgo o una idea excesiva, dilo claramente.
- Prueba antes de dar algo por terminado. Si no puedes probarlo, dilo.

### Publicar
- `main` es lo publicado: GitHub Pages lo sube solo. No borres ni cambies `CNAME`.
- No subas ni fusiones nada en `main` sin confirmación expresa del propietario. Antes di repositorio y rama.
- En cada cambio de la app sube la versión y la caché (abajo se dice dónde); si no, no sale el aviso «Actualizar».
- Nunca guardes contraseñas ni tokens en el repositorio.
- El repositorio es público: en `CLAUDE.md`, `NOTAS.md` y los commits, ni datos personales ni nada de documentos internos.

### Botón atrás
- Desde cualquier menú, ventana o subpantalla vuelve a la pantalla anterior; nunca cierra la app.
- Solo se sale desde la pantalla de inicio y con un aviso. En web: `history.pushState` + `popstate`.

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | Toda la app (HTML + CSS + JS en un archivo). Lleva `const VERSION='x.y'`. |
| `sw.js` | Service worker: red primero y caché de respaldo. Caché `adeslas-vNN`. |
| `provincias.json` | Lista del selector: `{"id","n","f","ed"}`, p. ej. `{"id":"soria","n":"Soria","f":"datos-soria.json","ed":"Catálogo de Servicios 2026"}`. La primera es la predeterminada. |
| `datos-<provincia>.json` | Datos de cada provincia (formato abajo). Ya hay las 9 de Castilla y León y Madrid (Comunidad de Madrid). |
| `concierto.json` | Resumen del concierto ISFAS, común a todas: la app lo inserta como sección detrás de `urgencias`. |
| `lib/minisearch.min.js` | Búsqueda tolerante a faltas (solo si no hay coincidencia exacta). |
| `herramientas/` | Scripts de extracción del PDF (Python + pdfplumber). No los usa la app. |

## Formato de `datos-<provincia>.json`

```
{ "ver":"1.0",
  "ents":[ ficha, ... ],        // buscador «Médicos y centros»
  "index":[["APELLIDOS, NOMBRE","15"], ...],   // índice de médicos y centros del PDF
  "mat":[["Alergología","15"], ...],            // índice de materias (en mayúscula solo la inicial)
  "sec":[ sección, ... ],       // botones de la portada, en este orden
  "prov":{"A CORUÑA":25, ...} } // asistencia nacional: provincia -> página (desplegable «Ir a provincia»)
```

Ficha: `{"k","z","s","p","c","m","d","t","n","cp","pg"}`
- `k` grupo: `Médicos`, `Pruebas diagnósticas`, `Tratamientos especiales`, `Centros hospitalarios`, `Urgencias`, `Atención especializada Nivel IV`.
- `z` zona (`Soria capital`, un pueblo o, en Nivel IV, otra provincia). `s` especialidad con solo la inicial en mayúscula; `p` especialidades extra.
- `c` centro (vacío si es un profesional por libre); `m` profesionales (`DR./DRA./SR./SRA. …`).
- `d` dirección; `t` teléfonos de 9 cifras sin espacios; `n` notas («CITA PREVIA.», horarios, avisos de erratas); `cp` código postal; `pg` página del PDF.

Sección: `{"id","t","d","p":[[pagina, html, (titulo opcional)], ...]}`. Ids habituales y orden:
`contacto, urg24, urgencias, hospitales*, cuadro, prov*, nivel4, mutual, nacional, cartera, normas, rural, sumario`
(* solo si la provincia los tiene). La app busca dentro de los bloques `tbody tr, li, p, .col, .flow>div`.

Clases HTML de las páginas:
- Listados en columnas: `<div class="flow">` con `fh` (título o especialidad), `fb` (centro o nombre) y `fl` (dirección, teléfono o nota); `gp` = separación antes del bloque.
- Teléfonos: `<a class="tl" href="tel:975239779">975239779</a>`.
- Tablas: `<div class="tw"><table class="t9|tr|tc">` con `thead`/`tbody`. `t9` = Nivel IV, `tr` = convenio rural, `tc` = cartera.
- Texto: `<p>`, `<ul><li>`, `<h4 class="h">`; índice general con `<div class="idx"><span>…</span><span>pág</span></div>`.
- **Número de página = índice de la página en el PDF** (la portada es la 0), aunque el PDF imprima números romanos.

## Añadir o actualizar una provincia (receta)

1. `pip install pdfplumber` y `pdftotext -layout catalogo.pdf catalogo.txt`. Haz un mapa de páginas (primera línea de cada una).
2. Copia `herramientas/generar_provincia.py` y ajusta las páginas de cada parte. El de Soria es la plantilla.
3. Claves del PDF (comprobadas en Soria):
   - El estilo de cada línea se saca de la fuente (`flow.style`): azul de 12 = provincia (asistencia nacional), azul de 10 = especialidad o grupo, azul en negrita de 8 = código postal o subtítulo, gris en negrita = centro o nombre, gris Light = dirección, teléfono o nota. En asistencia nacional, la negrita gris de 8 es el tipo de servicio y la de 7,5 el nombre.
   - Las columnas del cuadro siguen de una página a otra: arrastra la especialidad, el CP y el grupo `k`. Pon el número de columnas de cada página a mano (Soria: 15 y 16 tienen 3; 17 tiene 2).
   - En asistencia nacional, las columnas se sacan de la x de las dos palabras «SERVICIOS» de la cabecera. Une «SANTA CRUZ» + «DE TENERIFE».
   - La cartera de servicios y el convenio rural vienen **girados**. Para la cartera, agrupa los caracteres no verticales por la x. Las «X» con top ≈ 243/203/164/124/80 son Nivel 1/2/3/4/Centros. Para el rural basta `pdftotext -layout`, partiendo por 2 o más espacios (5 columnas).
   - **Iguales en todas las provincias** (comprobado palabra a palabra Segovia → Soria): teléfono de urgencias 24 h, cartera de referencia de las mutualidades, normas de uso y las páginas de entrada de urgencias, asistencia nacional y convenio rural. Se pueden copiar de `datos-segovia.json` cambiando el número de página. Compruébalo con difflib antes de copiar.
   - Cambian en cada provincia: contacto, urgencias, cuadro, Nivel IV, asistencia nacional (la propia provincia sí aparece), cartera, convenio rural, índices y sumario.
4. Verifica: que cada nombre de `index` esté en alguna ficha, que cada teléfono de las páginas del cuadro esté en `ents`, y que el número de filas sea razonable.
5. Añade la provincia a `provincias.json`, sube `VERSION` en `index.html` (+0.01) y la caché de `sw.js` (+1).
6. Prueba con `python3 -m http.server` y Playwright (`require('playwright')`, ya instalado). Elige la provincia en `#pvs`, abre `#/buscar` y todas las `#/s/<id>` e `#/indice`, y comprueba que no hay errores de consola.
7. Pide confirmación antes de publicar. Commit en español, con el formato `vX.YY: añade el catálogo de <Provincia>`.

## Estilo y normas

- Tema oscuro, morado `#7e22ce` y naranja `#f97316`, pensado para móvil (`max-width:520px`, botones de 48 px o más).
- Aviso de nueva versión: compara `VERSION` con el `index.html` del servidor.
- Script de «atrás» del móvil al final de `index.html`: pregunta antes de salir. No tocarlo.
- La app no recoge datos personales. Los teléfonos de urgencias (900 322 237) y de atención al cliente (900 50 50 40) están en la propia app.
- Si el catálogo tiene una errata evidente, se deja el dato y se explica en `n` (ejemplo en Segovia, Nivel IV).

## Madrid (v1.30, 21/12/2026)
- PDF de 502 páginas; generador propio: `herramientas/generar_madrid.py` (usa `flow.py` y `girada.py`). Mapa de páginas en su cabecera.
- 6.074 fichas, `datos-madrid.json` de 3,9 MB (unos 500 KB comprimido). Comprobado: los 5.375 nombres del índice del PDF tienen ficha y página, y todos los teléfonos del cuadro están en alguna ficha.
- Las páginas de asistencia nacional (I-XLII), la cartera (XLIII-XLVI) y siguientes llevan otra numeración impresa: en `index`/`sumario` se pasa a índice del PDF (+46 o 380 + romano).
- Nivel IV y cartera vienen **girados**: `girada.tabla(page)` reconstruye la tabla (pdfplumber la da traspuesta y con el texto al revés). La cartera de Madrid no es por niveles sino por hospital (una X por hospital).
- Urgencias (págs. 19-24): la población se deduce del nombre, la dirección o la tabla de hospitales.
- Erratas: Hospital San Rafael pág. 86 «91549944» (8 cifras), explicada en `n`.
- Mutualidades y normas son iguales a las de Valladolid (se copian). Ojo: el PDF de Zamora trae una versión más nueva de «mutualidades» (13/2/15, bilingüe) distinta de la de Valladolid y Madrid.
- `concierto.json`: los apartados propios de una comunidad van en `<div data-ca="…">…</div><!--ca-->` y la app solo enseña el de la comunidad de la provincia elegida (anexo 8 de Castilla y León y de Madrid).
