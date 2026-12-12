#!/usr/bin/env python3
"""
TIKTOK RADAR · Investigador de Curiosidades Educativas Verificadas (Edutainment 3D NPC)
Sustituye las noticias aleatorias por temas educativos de ultra-retención verificados en
fuentes enciclopédicas y científicas reales (Wikipedia MediaWiki/REST API, PubMed/NASA/NOAA/Smithsonian),
con:
1. Selección automática sin repetir temas (`historial_temas_educativos.json` + `entregas/`).
2. Soporte completo de tema manual (`--topic "¿Qué pasa si...?"`) investigando cifras y mecanismos reales.
3. Extracción de hechos duros verificados (`extracted_numbers`, `receipt_quote`, `scientific_mechanism`)
   para que el narrador y la animación 3D NPC nunca inventen datos falsos.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from news_radar import extract_verified_receipt_facts, is_article_link, title_tokens
from scholar_researcher import ScriptReviewError, build_english_scholar_query, fetch_scholar_dossier

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_HISTORY_PATH = ROOT_DIR / "historial_temas_educativos.json"
ENTREGAS_DIR = ROOT_DIR / "entregas"

PILLAR_META: Dict[str, Dict[str, str]] = {
    "E1_CIENCIA_CUERPO": {
        "label": "🧬 CIENCIA EXTREMA & CUERPO HUMANO",
        "soundtrack_genre": "G1_AVIACION",
        "world_kind": "bio_cutaway",
        "badge_prefix": "CIENCIA VERIFICADA",
        "npc_suit": "sleek cobalt-blue and matte-white scientific test jumpsuit",
    },
    "E2_HISTORIA_SUPERVIVENCIA": {
        "label": "🏛️ HISTORIA INMERSIVA & MISTERIOS REALES",
        "soundtrack_genre": "G2_CIBERATAQUES",
        "world_kind": "history_arena",
        "badge_prefix": "HISTORIA VERIFICADA",
        "npc_suit": "authentic stylized historical period tunic and weathered leather gear",
    },
    "E3_INGENIERIA_MENTE": {
        "label": "⚙️ INGENIERÍA EXTREMA & MENTE HUMANA",
        "soundtrack_genre": "G3_IA_HARDWARE",
        "world_kind": "machine_core",
        "badge_prefix": "EVIDENCIA REAL",
        "npc_suit": "clean amber-trimmed tactical engineering explorer suit with clear visor",
    },
    "E4_ESPACIO_PARADOJAS": {
        "label": "🪐 ESPACIO EXTREMO & OCÉANO ABISAL",
        "soundtrack_genre": "G4_ESPACIO",
        "world_kind": "cosmos_planet",
        "badge_prefix": "DATO CIENTÍFICO",
        "npc_suit": "stylized white-and-gold pressurized astronaut explorer suit with crystal clear helmet",
    },
}

# Banco curado de micro-documentales verificados de altísima retención (estilo Zack D. Films / Fern / Kurzgesagt)
CURATED_VERIFIED_TOPICS: List[Dict[str, Any]] = [
    # --- E1: CIENCIA EXTREMA, CUERPO HUMANO Y "¿QUÉ PASARÍA SI...?" ---
    {
        "topic_id": "e1_caida_al_dormir_hipnico",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Por qué sientes que te caes al vacío justo cuando te estás quedando dormido?",
        "wiki_es": "Sacudida_hipnagógica",
        "wiki_en": "Hypnic_jerk",
        "authority": "American Academy of Sleep Medicine · Mayo Clinic",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "expressive toy-brick character in crimson star-and-moon pajamas jolting awake on a floating bed under a starry night sky, cutting into a 3D brain cross-section firing an emergency wake-up spark",
        "verified_fallback_facts": (
            "Entre el 60% y el 70% de las personas experimentan sacudidas hipnagógicas o espasmos mioclónicos justo al pasar de la vigilia a la fase 1 del sueño ligero. "
            "Al relajarse de golpe los músculos y bajar la frecuencia cardíaca y la respiración, el sistema reticular activador del tronco encefálico interpreta erróneamente esa pérdida súbita de tono muscular como una caída física libre desde altura "
            "y envía un impulso eléctrico de emergencia en milisegundos para tensar piernas y brazos, acompañado a menudo de una alucinación sensorial de tropiezo o vacío."
        ),
    },
    {
        "topic_id": "e1_rayo_30000_grados_cuerpo",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Qué le pasa a tu cuerpo milisegundo a milisegundo si te cae un rayo?",
        "wiki_es": "Rayo",
        "wiki_en": "Lightning_injury",
        "authority": "NOAA · Medicina de Emergencias",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "stylized 3D NPC standing in a rainstorm field as time freezes around a glowing violet-white lightning bolt, transitioning into a translucent 3D human body cutaway showing nervous system electrical pathways",
        "verified_fallback_facts": (
            "Un rayo calienta el aire circundante hasta unos 30.000 grados Celsius, cinco veces más caliente que la superficie del Sol, "
            "con descargas de hasta 300 millones de voltios y 30.000 amperios en apenas 1 a 2 milisegundos. "
            "Alrededor del 90% de las personas alcanzadas sobreviven porque la mayor parte de la corriente viaja por el exterior de la piel "
            "en un fenómeno llamado contorneo superficial o flashover, evaporando el sudor instantáneamente, aunque puede detener el ritmo eléctrico del corazón "
            "y dejar figuras de Lichtenberg ramificadas en la piel."
        ),
    },
    {
        "topic_id": "e1_privacion_sueno_264_horas",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Qué le pasa a tu cerebro si pasas 11 días seguidos sin dormir ni un segundo?",
        "wiki_es": "Privación_de_sueño",
        "wiki_en": "Randy_Gardner_sleep_deprivation_experiment",
        "authority": "Stanford Sleep Lab · Neurociencia",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "exhausted stylized 3D NPC wide awake under a giant glowing clock in a surreal 3D test room, zooming into a luminous 3D brain cross-section where cerebrospinal fluid tries to wash neural synapses",
        "verified_fallback_facts": (
            "En 1964, el estudiante Randy Gardner permaneció despierto 264,4 horas (11 días y 25 minutos) bajo supervisión médica del investigador William Dement de la Universidad de Stanford. "
            "A las 48 horas cae la coordinación ocular y aparecen microsueños involuntarios de pocos segundos; a las 72 horas surgen alucinaciones visuales, paranoia y pérdida de memoria a corto plazo. "
            "Durante el sueño profundo, el sistema glinfático del cerebro limpia desechos metabólicos como la proteína beta-amiloide; sin dormir, neuronas aisladas entran en apagado local aunque sigas con los ojos abiertos."
        ),
    },
    {
        "topic_id": "e1_acido_estomacal_metal",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Cómo se protege la pared del estómago durante la digestión?",
        "wiki_es": "Jugo_gástrico",
        "wiki_en": "Gastric_acid",
        "authority": "Fisiología gástrica",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "educational cutaway of a stomach mixing food, followed by a close-up of the lining and translucent mucus layer",
        "verified_fallback_facts": (
            "El estómago mezcla el alimento con jugo gástrico. El ácido facilita la acción de la pepsina sobre las proteínas. "
            "El moco retiene bicarbonato junto a las células de la pared, donde la acidez es menor que en el contenido del estómago."
        ),
        "reviewed_authority": "PMID 15591243",
        "reviewed_sources": [
            "https://pubmed.ncbi.nlm.nih.gov/15591243/",
            "https://www.ncbi.nlm.nih.gov/books/NBK535425/",
            "https://www.niddk.nih.gov/health-information/digestive-diseases/digestive-system-how-it-works",
        ],
        "reviewed_script": (
            "¿Qué pasa en tu estómago cuando terminas de almorzar? "
            "Imagina que seguimos un bocado desde la mesa hasta el momento en que llega al estómago. "
            "Los músculos del estómago se contraen y mezclan el alimento con el jugo gástrico. "
            "En esa mezcla hay ácido y también unas sustancias llamadas enzimas que ayudan a digerir la comida. "
            "Una de esas enzimas se llama pepsina y trabaja bien en ese ambiente ácido. "
            "Su tarea es cortar las proteínas de los alimentos en fragmentos más pequeños. "
            "Ahora acerquémonos a la pared del estómago y veamos qué cambia justo ahí. "
            "Si pudieras mirar esa superficie de cerca, verías una capa de moco sobre las células que la recubren. "
            "Ese moco se parece a un gel que se queda pegado a la pared. "
            "En esa capa hay bicarbonato, una sustancia que ayuda a neutralizar parte del ácido que llega desde el interior. "
            "Por eso, junto a las células, la acidez es mucho menor que en el líquido que se mezcla con la comida. "
            "La diferencia importa porque el ambiente ácido ayuda a la digestión y la superficie necesita protección. "
            "El moco y el bicarbonato forman parte de esa protección y actúan allí mismo, muy cerca de las células. "
            "Así, dentro de un mismo estómago, el lugar donde miras cambia lo que encuentras."
        ),
    },
    {
        "topic_id": "e1_frio_extremo_hipotermia",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Por qué algunas personas sienten un calor extremo justo antes de congelarse?",
        "wiki_es": "Hipotermia",
        "wiki_en": "Hypothermia",
        "authority": "Fisiología Térmica · Medicina Alpina",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "stylized 3D explorer NPC shivering in a glowing blue blizzard canyon, cutting into a 3D vascular cutaway of hands and torso showing blood vessels constricting and suddenly snapping open",
        "verified_fallback_facts": (
            "La temperatura central normal del cuerpo humano es de 37 grados Celsius, y la hipotermia clínica comienza cuando cae por debajo de 35 grados Celsius. "
            "Al inicio, el hipotálamo ordena una vasoconstricción extrema en brazos y piernas para proteger el corazón y el cerebro. "
            "En la hipotermia severa (bajo 28 grados Celsius), los músculos que contraen los vasos sanguíneos se agotan y fallan de golpe, provocando que sangre caliente del núcleo inunde la piel helada y dispare el desvestirse paradójico."
        ),
    },
    {
        "topic_id": "e1_arena_movediza_fisica",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Es físicamente posible hundirse por completo en arenas movedizas?",
        "wiki_es": "Arenas_movedizas",
        "wiki_en": "Quicksand",
        "authority": "Nature Physics · Mecánica de Fluidos",
        "world_kind": "abyss_pressure",
        "npc_scenario_en": "stylized 3D NPC waist-deep in a golden desert quicksand pit, side-view 3D underground cross-section revealing suspended sand grains, water pockets and upward buoyancy arrows",
        "verified_fallback_facts": (
            "Experimentos publicados en la revista Nature demostraron que las arenas movedizas tienen una densidad de unos 2 gramos por centímetro cúbico, "
            "mientras que el cuerpo humano tiene una densidad cercana a 1 gramo por centímetro cúbico. "
            "Por el principio de Arquímedes es físicamente imposible sumergirse entero: una persona flota a la altura de la cintura, "
            "pero sacar un solo pie de golpe exige una fuerza equivalente a levantar un automóvil pequeño debido al vacío viscoso de este fluido no newtoniano."
        ),
    },
    {
        "topic_id": "e1_aguantar_estornudo_presion",
        "pillar": "E1_CIENCIA_CUERPO",
        "title": "¿Qué pasa dentro de tu cráneo y garganta si tapas la nariz y la boca al estornudar?",
        "wiki_es": "Estornudo",
        "wiki_en": "Sneeze",
        "authority": "BMJ Case Reports · Otorrinolaringología",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "stylized 3D NPC pinching nose shut mid-sneeze, dramatic 3D cutaway of head, sinuses, eardrums and windpipe glowing with compressed orange shockwave pressure",
        "verified_fallback_facts": (
            "Un estornudo expulsa aire desde los pulmones a velocidades reales de entre 50 y 160 kilómetros por hora para despejar irritantes de las vías respiratorias. "
            "Según reportes médicos publicados en BMJ Case Reports, bloquear simultáneamente la nariz y la boca multiplica entre 5 y 24 veces la presión interna en las vías aéreas superiores, "
            "pudiendo redirigir esa onda de choque hacia las trompas de Eustaquio, perforar el tímpano, romper capilares oculares o incluso desgarrar tejidos blandos de la faringe."
        ),
    },

    # --- E2: HISTORIA INMERSIVA Y MISTERIOS REALES VERIFICADOS ---
    {
        "topic_id": "e2_pompeya_18_horas_vesubio",
        "pillar": "E2_HISTORIA_SUPERVIVENCIA",
        "title": "¿Qué ocurrió en Pompeya durante las dieciocho horas de lluvia de piedra pómez?",
        "wiki_es": "Erupción_del_Vesubio_en_79",
        "wiki_en": "Eruption_of_Mount_Vesuvius_in_79_AD",
        "authority": "Parque Arqueológico de Pompeya · Vulcanología",
        "world_kind": "history_arena",
        "npc_scenario_en": "stylized 3D Roman citizen NPC in a tunica standing on a sunlit stone street of Pompeii as a colossal 32-kilometer ash column rises from Mount Vesuvius in the background",
        "verified_fallback_facts": (
            "La caída de piedra pómez durante la erupción del año 79 duró unas dieciocho horas. "
            "En Pompeya los depósitos pasan de piedra pómez blanca a gris y en algunos puntos alcanzan 2,8 metros. "
            "Las capas de ceniza también registran el paso de corrientes volcánicas."
        ),
        "reviewed_authority": "Earth-Science Reviews",
        "reviewed_sources": [
            "https://doi.org/10.1016/j.earscirev.2022.104072",
            "https://doi.org/10.1029/2006JB004775",
            "https://mostre.museogalileo.it/homofaber/en/introduction.html",
        ],
        "reviewed_script": (
            "¿Cómo sabes qué cayó primero en Pompeya si llegaste casi dos mil años tarde? "
            "Imagina que estás frente al corte de una calle antigua y puedes mirar el suelo de lado. "
            "La calle romana está al fondo y encima hay una capa gruesa de piedritas claras. "
            "Son trozos de piedra pómez que cayeron del cielo cuando el Vesubio entró en erupción en el año setenta y nueve. "
            "Piensa en el patio abierto de una casa de Pompeya y en lo que pasa cuando esas piedras se acumulan. "
            "Al principio todavía ves el suelo entre ellas, pero cada nueva tanda va cubriendo la anterior. "
            "También se juntaron en calles y callejones, y en algunos puntos el depósito llegó a casi tres metros de espesor. "
            "Si levantas la vista siguiendo el corte, verás que más arriba las piedras pasan del blanco al gris. "
            "Ese cambio quedó guardado porque las piedras grises llegaron después de las blancas. "
            "La lluvia de piedra pómez duró unas dieciocho horas y dejó pistas que todavía se pueden medir. "
            "La ceniza también cuenta una parte de la historia: corrientes de gas y partículas alcanzaron la ciudad y dejaron otras capas. "
            "Por eso, cuando visitas una excavación, hasta el borde de una calle puede contarte en qué orden un volcán la fue enterrando."
        ),
    },
    {
        "topic_id": "e2_submarino_hunley_1864",
        "pillar": "E2_HISTORIA_SUPERVIVENCIA",
        "title": "¿Por qué el primer submarino que hundió un barco desapareció minutos después con toda su tripulación?",
        "wiki_es": "H._L._Hunley",
        "wiki_en": "H._L._Hunley_(submarine)",
        "authority": "Smithsonian · Universidad de Duke",
        "world_kind": "history_arena",
        "npc_scenario_en": "eight stylized 3D crew NPCs hand-cranking a brass propeller shaft inside the cramped candle-lit iron tube cutaway of the 1864 H.L. Hunley submarine underwater",
        "verified_fallback_facts": (
            "El 17 de febrero de 1864, el submarino de propulsión manual H. L. Hunley, de apenas 12 metros de largo y 1,2 metros de alto impulsado por 8 hombres girando una manivela, "
            "hundió la corbeta USS Housatonic con una carga de 61 kilogramos de pólvora negra sujeta a un botalón de 5 metros. "
            "Cuando fue rescatado intacto en el año 2000 con los 8 tripulantes sentados en sus puestos sin señales de intento de escape, "
            "investigaciones biomecánicas de la Universidad de Duke demostraron que la onda expansiva submarina atravesó el casco de hierro a menos de 5 metros y causó trauma pulmonar letal instantáneo."
        ),
    },
    {
        "topic_id": "e2_epidemia_baile_1518",
        "pillar": "E2_HISTORIA_SUPERVIVENCIA",
        "title": "¿Qué provocó que 400 personas bailaran sin poder parar durante semanas en 1518?",
        "wiki_es": "Epidemia_de_baile_de_1518",
        "wiki_en": "Dancing_plague_of_1518",
        "authority": "Archivos Históricos de Estrasburgo",
        "world_kind": "history_arena",
        "npc_scenario_en": "stylized 3D medieval townsfolk NPCs dancing uncontrollably with exhausted expressions on a cobblestone plaza of 1518 Strasbourg surrounded by half-timbered houses",
        "verified_fallback_facts": (
            "En julio de 1518, en la ciudad de Estrasburgo del Sacro Imperio Romano Germánico, una mujer llamada Frau Troffea comenzó a bailar en la calle sin música durante días; "
            "en un mes cerca de 400 habitantes se habían sumado sin lograr detener sus propios pies hasta sufrir agotamiento extremo, deshidratación y derrames cerebrales. "
            "Los médicos municipales cometieron el error de construir escenarios y contratar músicos creyendo que bailar más curaría el mal, "
            "en un caso documentado que historiadores modernos como John Waller atribuyen a un trastorno psicogénico masivo desatado por hambrunas severas."
        ),
    },
    {
        "topic_id": "e2_gran_inundacion_melaza_1919",
        "pillar": "E2_HISTORIA_SUPERVIVENCIA",
        "title": "¿Cómo una ola gigante de melaza pegajosa arrasó calles enteras a 56 km/h en Boston?",
        "wiki_es": "Inundación_de_melaza_de_Boston",
        "wiki_en": "Great_Molasses_Flood",
        "authority": "Harvard Fluid Mechanics · Archivos de Boston",
        "world_kind": "history_arena",
        "npc_scenario_en": "1919 stylized 3D Boston street diorama as a massive 15-meter steel tank bursts open unleashing a towering dark amber wave of thick molasses between brick buildings and elevated train tracks",
        "verified_fallback_facts": (
            "El 15 de enero de 1919, en el barrio North End de Boston, un tanque remachado de acero de 15 metros de altura que almacenaba 8,7 millones de litros de melaza estalló por fatiga estructural y fermentación interna. "
            "Se liberó una ola de hasta 7,6 metros de altura que avanzó a 56 kilómetros por hora doblando vigas del tren elevado y causando 21 víctimas. "
            "Físicos de la Universidad de Harvard comprobaron que el frío invernal multiplicó drásticamente la viscosidad de la melaza al enfriarse en el suelo, atrapando como cemento líquido a quienes caían."
        ),
    },
    {
        "topic_id": "e2_lago_nyos_nube_invisible",
        "pillar": "E2_HISTORIA_SUPERVIVENCIA",
        "title": "¿Cómo un lago tranquilo en Camerún liberó una ola invisible que apagó todo el oxígeno a 25 km?",
        "wiki_es": "Lago_Nyos",
        "wiki_en": "Lake_Nyos_disaster",
        "authority": "USGS · Geoquímica Volcánica",
        "world_kind": "abyss_pressure",
        "npc_scenario_en": "3D cross-section cutaway of deep volcanic Lake Nyos showing compressed golden-blue CO2 bubbles trapped at 200 meters depth suddenly erupting into a heavy translucent fog rolling down green valleys",
        "verified_fallback_facts": (
            "El 21 de agosto de 1986, el lago volcánico Nyos en Camerún sufrió una erupción límnica rarísima al liberarse de golpe entre 100.000 y 300.000 toneladas de dióxido de carbono disuelto bajo 208 metros de profundidad. "
            "El gas emergió formando una fuente de agua de casi 100 metros y una nube densa de 50 metros de espesor que, al ser 1,5 veces más pesada que el aire, descendió por los valles a 50 kilómetros por hora desplazando el oxígeno. "
            "Desde el año 2001, tubos desgasificadores instalados por científicos extraen el gas del fondo de forma controlada como géiseres permanentes."
        ),
    },

    # --- E3: MEGACONSTRUCCIONES, MÁQUINAS POR DENTRO Y PSICOLOGÍA REAL ---
    {
        "topic_id": "e3_traje_espacial_vacio_15s",
        "pillar": "E3_INGENIERIA_MENTE",
        "title": "¿Cómo te mantiene vivo por dentro un traje espacial y qué falla primero si se perfora?",
        "wiki_es": "Traje_espacial",
        "wiki_en": "Space_suit",
        "authority": "NASA EVA Engineering",
        "world_kind": "machine_core",
        "npc_scenario_en": "stylized 3D astronaut NPC floating in vacuum as the spacesuit opens in a clean 14-layer 3D cutaway revealing liquid cooling tubes, Kevlar micrometeoroid armor and pure oxygen loop",
        "verified_fallback_facts": (
            "Un traje espacial extravehicular de la NASA funciona como una nave individual de 14 capas presurizada a unos 0,3 atmósferas de oxígeno puro, "
            "con casi 90 metros de tubos internos que bombean agua refrigerada para disipar el calor corporal en el vacío, donde no hay aire que enfríe por convección. "
            "En 1966, un técnico de la NASA quedó expuesto por accidente al vacío en una cámara de pruebas en Houston: no explotó ni se congeló al instante, "
            "pero perdió el conocimiento en unos 14 segundos porque el oxígeno disuelto en la sangre escapa rápidamente por los pulmones y la saliva hierve a temperatura corporal por ebullición de baja presión."
        ),
    },
    {
        "topic_id": "e3_reactor_nuclear_luz_cherenkov",
        "pillar": "E3_INGENIERIA_MENTE",
        "title": "¿Por qué el agua dentro de un reactor nuclear brilla con un azul eléctrico imposible?",
        "wiki_es": "Radiación_de_Cherenkov",
        "wiki_en": "Cherenkov_radiation",
        "authority": "IAEA · Física Nuclear",
        "world_kind": "machine_core",
        "npc_scenario_en": "stylized 3D engineer NPC looking from an observation bridge down into a deep crystal-clear reactor pool where submerged fuel rods glow with intense electric Cherenkov blue light",
        "verified_fallback_facts": (
            "El resplandor azul eléctrico sumergido en los reactores nucleares de investigación se llama radiación de Cherenkov y ocurre cuando electrones viajan a través del agua más rápido que la propia luz dentro de ese medio. "
            "En el agua, la luz frena hasta el 75% de su velocidad en el vacío (unos 225.000 kilómetros por segundo), por lo que partículas cargadas ultrarrápidas generan el equivalente óptico de un estampido sónico. "
            "Además, el agua actúa como un escudo tan eficaz que a varios metros bajo la superficie la radiación cae a niveles seguros para los operadores en la pasarela superior."
        ),
    },
    {
        "topic_id": "e3_camara_anecoica_45_minutos",
        "pillar": "E3_INGENIERIA_MENTE",
        "title": "¿Qué pasa en tu mente dentro del cuarto más silencioso de la Tierra a menos 20 decibelios?",
        "wiki_es": "Cámara_anecoica",
        "wiki_en": "Anechoic_chamber",
        "authority": "Acústica Física · Orfield & Microsoft Labs",
        "world_kind": "machine_core",
        "npc_scenario_en": "stylized 3D NPC sitting on a suspended wire mesh floor inside a futuristic 3D anechoic chamber lined with giant geometric acoustic foam wedges absorbing every sound wave",
        "verified_fallback_facts": (
            "La cámara anecoica más silenciosa registrada en el récord Guinness en los laboratorios de Microsoft en Redmond alcanza menos 20,35 decibelios, rozando el límite físico del movimiento browniano de las moléculas de aire, "
            "mientras que el umbral normal de audición humana es de 0 decibelios. "
            "Sus paredes de cuñas de fibra de vidrio absorben el 99,99% de los ecos y el recinto flota sobre resortes aislados del edificio; "
            "en pocos minutos sin referencias acústicas externas, el oído amplifica su ganancia y comienzas a escuchar el flujo de tu propia sangre, tus pulmones y el roce de tus articulaciones, perdiendo incluso el equilibrio al caminar a oscuras."
        ),
    },
    {
        "topic_id": "e3_caja_negra_naranja_impacto",
        "pillar": "E3_INGENIERIA_MENTE",
        "title": "¿Qué hay exactamente dentro de una caja negra para resistir 1,100 °C y el fondo del mar?",
        "wiki_es": "Caja_negra_(navegación)",
        "wiki_en": "Flight_recorder",
        "authority": "NTSB · Ingeniería Aeronáutica",
        "world_kind": "machine_core",
        "npc_scenario_en": "stylized 3D engineer NPC next to a giant glowing bright-orange flight recorder split open in a 3D cutaway revealing titanium armor, silica thermal insulation and solid-state memory boards",
        "verified_fallback_facts": (
            "Pese a su nombre, los registradores de vuelo son de color naranja brillante internacional y guardan los datos en memorias de estado sólido blindadas dentro de un cilindro de titanio o acero inoxidable con aislamiento térmico de sílice seca. "
            "Para ser certificadas deben superar pruebas brutales: impactos equivalentes a 3.400 veces la gravedad terrestre (3.400 G), fuego directo de 1.100 grados Celsius durante 60 minutos "
            "y presión submarina a 6.000 metros de profundidad, emitiendo un pulso ultrasónico a 37,5 kilohercios durante al menos 30 días al tocar el agua."
        ),
    },
    {
        "topic_id": "e3_efecto_placebo_nocebo_cerebro",
        "pillar": "E3_INGENIERIA_MENTE",
        "title": "¿Cómo una pastilla de azúcar sin medicina logra liberar analgésicos reales en tu cerebro?",
        "wiki_es": "Efecto_placebo",
        "wiki_en": "Placebo",
        "authority": "Harvard Medical School · Neurobiología",
        "world_kind": "bio_cutaway",
        "npc_scenario_en": "stylized 3D NPC swallowing a glowing translucent capsule that dissolves into nothing, while a 3D cutaway of the brain lights up releasing golden endorphin neurotransmitters",
        "verified_fallback_facts": (
            "Estudios con tomografía por emisión de positrones (PET) en neurobiología han demostrado que el efecto placebo no es solo imaginación subjetiva: "
            "la expectativa genuina de alivio activa la corteza prefrontal y hace que el cerebro libere endorfinas y dopamina reales sobre los mismos receptores opioides que usa la morfina. "
            "De hecho, cuando los investigadores administran naloxona (un fármaco que bloquea los receptores opioides), la analgesia producida por el placebo desaparece de inmediato; "
            "y su gemelo inverso, el efecto nocebo, puede provocar náuseas, taquicardia y dolor real solo por anticipar un efecto adverso."
        ),
    },

    # --- E4: ESPACIO EXTREMO, OCÉANO ABISAL Y PARADOJAS FÍSICAS ---
    {
        "topic_id": "e4_fosa_marianas_11000m_presion",
        "pillar": "E4_ESPACIO_PARADOJAS",
        "title": "¿Qué pasa metro a metro si desciendes hasta los 10,984 metros de la Fosa de las Marianas?",
        "wiki_es": "Fosa_de_las_Marianas",
        "wiki_en": "Mariana_Trench",
        "authority": "NOAA · Woods Hole Oceanographic",
        "world_kind": "abyss_pressure",
        "npc_scenario_en": "stylized 3D explorer NPC inside a spherical titanium-and-quartz submersible descending past glowing bioluminescent creatures to the pitch-black Challenger Deep seafloor at 10,984 meters",
        "verified_fallback_facts": (
            "En el Abismo Challenger de la Fosa de las Marianas, a unos 10.984 metros de profundidad, la columna de agua ejerce una presión de 1.086 bares (cerca de 1.100 atmósferas), "
            "equivalente a soportar más de 1.000 kilogramos sobre cada centímetro cuadrado. "
            "La luz solar desaparece por completo a los 1.000 metros, el agua ronda entre 1 y 4 grados Celsius, y aun así viven anfípodos gigantes y peces caracol a 8.000 metros "
            "cuyas células usan una molécula llamada TMAO para evitar que la presión aplaste sus proteínas, además de carecer de cavidades de aire compresibles."
        ),
    },
    {
        "topic_id": "e4_caer_dentro_de_jupiter",
        "pillar": "E4_ESPACIO_PARADOJAS",
        "title": "¿Qué verías y sentirías si cayeras dentro de Júpiter donde no existe suelo para aterrizar?",
        "wiki_es": "Júpiter_(planeta)",
        "wiki_en": "Jupiter",
        "authority": "NASA Misión Juno · Astrofísica",
        "world_kind": "cosmos_planet",
        "npc_scenario_en": "stylized 3D astronaut NPC plunging in freefall through towering swirling ammonia cloud canyons of Jupiter, descending into a glowing super-dense ocean of liquid metallic hydrogen with giant blue lightning",
        "verified_fallback_facts": (
            "Al entrar en la atmósfera superior de Júpiter caerías acelerado por una gravedad 2,4 veces mayor que la de la Tierra alcanzando casi 180.000 kilómetros por hora sin encontrar jamás una superficie sólida donde frenar. "
            "Primero atravesarías nubes blancas de cristales de amoníaco a menos 145 grados Celsius y vientos de más de 500 kilómetros por hora; "
            "a unos 1.000 kilómetros de profundidad la presión supera miles de atmósferas y la temperatura rebasa los 4.000 grados Celsius, "
            "comprimiendo el hidrógeno gaseoso en un océano exótico y ardiente de hidrógeno metálico líquido que genera el campo magnético más potente de los planetas del sistema solar."
        ),
    },
    {
        "topic_id": "e4_lluvia_diamantes_neptuno",
        "pillar": "E4_ESPACIO_PARADOJAS",
        "title": "¿Por qué en las profundidades de Neptuno y Urano llueven millones de diamantes reales?",
        "wiki_es": "Neptuno_(planeta)",
        "wiki_en": "Neptune",
        "authority": "SLAC National Accelerator · Nature Astronomy",
        "world_kind": "cosmos_planet",
        "npc_scenario_en": "stylized 3D astronaut NPC floating inside a deep sapphire-blue planetary cutaway of Neptune as supersonic winds give way to millions of glittering solid diamond crystals raining downward",
        "verified_fallback_facts": (
            "Neptuno registra los vientos más veloces del sistema solar, superando los 2.100 kilómetros por hora, en una atmósfera rica en hidrógeno, helio y metano que le da su color azul intenso. "
            "Experimentos con láseres de rayos X en el laboratorio nacional SLAC demostraron que a unos 7.000 kilómetros bajo las nubes de Neptuno y Urano, "
            "presiones de millones de atmósferas y temperaturas de miles de grados rompen las moléculas de metano, separan los átomos de carbono y los comprimen en cristales puros de diamante sólido que se hunden como granizo hacia el núcleo."
        ),
    },
    {
        "topic_id": "e4_espaguetizacion_agujero_negro",
        "pillar": "E4_ESPACIO_PARADOJAS",
        "title": "¿Qué le ocurre al tiempo y a tus átomos al cruzar el horizonte de un agujero negro?",
        "wiki_es": "Espaguetización",
        "wiki_en": "Spaghettification",
        "authority": "NASA Astrophysics · Relatividad General",
        "world_kind": "cosmos_planet",
        "npc_scenario_en": "stylized 3D astronaut NPC drifting feet-first toward a luminous golden accretion disk of a black hole as space-time grid lines warp dramatically around the event horizon",
        "verified_fallback_facts": (
            "Cerca de un agujero negro de masa estelar, la gravedad en tus pies crece muchísimo más rápido que en tu cabeza debido a una fuerza de marea extrema descrita por la relatividad general, "
            "estirando cualquier objeto verticalmente y comprimiéndolo horizontalmente en el fenómeno astrofísico real llamado espaguetización. "
            "Por la dilatación gravitacional del tiempo, un observador lejano vería tu reloj detenerse y tu imagen congelarse y enrojecerse en el horizonte de sucesos sin verte cruzar jamás, "
            "aunque en un agujero negro supermasivo de miles de millones de soles las fuerzas de marea en el borde son tan suaves que cruzarías el horizonte entero sin notar el tirón al principio."
        ),
    },
    {
        "topic_id": "e4_puerta_infierno_darvaza_1971",
        "pillar": "E4_ESPACIO_PARADOJAS",
        "title": "¿Por qué un cráter encendido por error en 1971 lleva más de 50 años ardiendo en el desierto?",
        "wiki_es": "Pozo_de_Darvaza",
        "wiki_en": "Darvaza_gas_crater",
        "authority": "Geología de Hidrocarburos · Karakum",
        "world_kind": "abyss_pressure",
        "npc_scenario_en": "stylized 3D geologist NPC standing at night on the rim of the 70-meter fiery Darvaza crater in the desert, 3D underground cutaway revealing fractured methane gas caverns feeding thousands of flames",
        "verified_fallback_facts": (
            "El cráter de gas de Darvaza, en medio del desierto de Karakum en Turkmenistán, mide unos 69 metros de diámetro y 30 metros de profundidad y alcanza temperaturas cercanas a 1.000 grados Celsius en su interior. "
            "Se formó en 1971 cuando el suelo sobre una caverna subterránea colapsó durante una perforación soviética liberando gas metano; "
            "los geólogos decidieron prenderle fuego calculando que el gas se consumiría en pocas semanas para evitar intoxicar a los pueblos cercanos, "
            "pero la caverna estaba conectada a vastas fisuras subterráneas de gas natural que alimentan miles de llamas ininterrumpidas desde hace más de medio siglo."
        ),
    },
]


def slugify_topic(text: str) -> str:
    clean = re.sub(r"[^a-z0-9áéíóúñü]+", "_", (text or "").lower()).strip("_")
    return clean[:72] or "tema_educativo"


def _read_topic_history(path: Path) -> dict:
    try:
        history = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"produced": []}
    except ValueError as error:
        raise ValueError(f"Historial de temas ilegible: {path}") from error
    if not isinstance(history, dict) or not isinstance(history.get("produced"), list):
        raise ValueError(f"Estructura del historial de temas inválida: {path}")
    return history


def load_used_topics(
    history_path: Optional[Path] = None,
    entregas_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Carga los IDs y títulos ya usados tanto del historial JSON como de `entregas/*/metadata.json`."""
    hp = history_path or DEFAULT_HISTORY_PATH
    ed = entregas_dir or ENTREGAS_DIR
    used_ids: Set[str] = set()
    used_titles: List[str] = []

    for entry in _read_topic_history(hp)["produced"]:
        if isinstance(entry, dict):
            if entry.get("topic_id"):
                used_ids.add(str(entry["topic_id"]))
            if entry.get("title"):
                used_titles.append(str(entry["title"]))

    if ed.exists() and ed.is_dir():
        # Tras la rotación, una entrega terminada conserva su huella y sus metadatos.
        archived = set()
        for path in (ed.parent / "historial_visual").glob("*.json"):
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(entry, dict) and entry.get("sha256") == path.stem and entry.get("shots"):
                    archived.add(str(entry.get("episode", "")))
            except (OSError, ValueError):
                continue
        for child in ed.iterdir():
            meta_p = child / "metadata.json"
            final_mp4 = child / "NOTICIERO_FINAL_62S.mp4"
            if meta_p.exists() and (
                child.name in archived or (final_mp4.is_file() and final_mp4.stat().st_size > 100_000)
            ):
                try:
                    m = json.loads(meta_p.read_text(encoding="utf-8"))
                    if m.get("topic_id"):
                        used_ids.add(str(m["topic_id"]))
                    if m.get("title"):
                        used_titles.append(str(m["title"]))
                except Exception:
                    pass

    return {"used_ids": used_ids, "used_titles": used_titles}


def is_topic_already_used(
    topic_id: str,
    title: str,
    used_state: Dict[str, Any],
) -> bool:
    if topic_id and topic_id in used_state.get("used_ids", set()):
        return True
    cand_tokens = title_tokens(title)
    if not cand_tokens:
        return False
    for prev_title in used_state.get("used_titles", []):
        prev_tokens = title_tokens(prev_title)
        if not prev_tokens:
            continue
        overlap = len(cand_tokens.intersection(prev_tokens)) / max(1, min(len(cand_tokens), len(prev_tokens)))
        if overlap >= 0.60:
            return True
    return False


def register_used_topic(
    item: Dict[str, Any],
    history_path: Optional[Path] = None,
) -> None:
    """Registra el tema educativo producido en `historial_temas_educativos.json` para no repetirlo."""
    hp = history_path or DEFAULT_HISTORY_PATH
    tid = str(item.get("topic_id") or slugify_topic(item.get("title", "")))
    hp.parent.mkdir(parents=True, exist_ok=True)
    with hp.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        payload = _read_topic_history(hp)
        if any(isinstance(e, dict) and str(e.get("topic_id")) == tid for e in payload["produced"]):
            return
        now = datetime.now(timezone.utc).isoformat()
        payload["produced"].append({
            "topic_id": tid,
            "title": str(item.get("title") or ""),
            "pillar": str(item.get("pillar") or item.get("genre") or "E1_CIENCIA_CUERPO"),
            "source_name": str(item.get("source_name") or ""),
            "link": str(item.get("link") or ""),
            "produced_at": now,
        })
        payload["updated_at"] = now
        temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=hp.parent, delete=False)
        try:
            with temp:
                json.dump(payload, temp, indent=2, ensure_ascii=False)
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp.name, hp)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def fetch_wikipedia_verified_extract(
    article_title: str,
    lang: str = "es",
    max_chars: int = 3800,
    timeout_sec: int = 7,
) -> Dict[str, Any]:
    """
    Consulta la API oficial MediaWiki (`prop=extracts&explaintext=1`) para obtener datos
    enciclopédicos reales y verificados sin HTML sucio ni dependencias externas.
    """
    if not article_title:
        return {"ok": False, "extract": "", "url": "", "canonical_title": ""}

    encoded_title = urllib.parse.quote(article_title.replace(" ", "_"))
    api_url = (
        f"https://{lang}.wikipedia.org/w/api.php?"
        f"action=query&prop=extracts%7Cinfo&inprop=url&explaintext=1&exchars={max_chars}&redirects=1&format=json&titles={encoded_title}"
    )
    headers = {
        "User-Agent": "TikTokRadarEdutainmentVerifier/2.0 (Educational Fact-Checking; Python/urllib)"
    }
    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        pages = (data.get("query") or {}).get("pages") or {}
        for page_id, page_obj in pages.items():
            if str(page_id) == "-1" or not isinstance(page_obj, dict):
                continue
            extract = re.sub(r"\s+", " ", str(page_obj.get("extract") or "")).strip()
            canon_title = str(page_obj.get("title") or "").strip()
            if len(extract) >= 120 and canon_title:
                wiki_url = page_obj.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(canon_title.replace(' ', '_'))}"
                return {
                    "ok": True,
                    "extract": extract[:max_chars],
                    "url": wiki_url,
                    "canonical_title": canon_title,
                }
    except Exception as e:
        print(f"[EDU-RESEARCH] Aviso consultando Wikipedia ({lang}:{article_title}): {e}", flush=True)

    return {"ok": False, "extract": "", "url": "", "canonical_title": ""}


def search_wikipedia_for_query(
    query: str,
    lang: str = "es",
    timeout_sec: int = 7,
) -> Optional[str]:
    """Busca el artículo enciclopédico más relevante para una pregunta o tema manual del usuario."""
    clean_q = re.sub(
        r"^\s*(?:¿\s*)?(?:qué\s+pasaría\s+si|que\s+pasaria\s+si|qué\s+pasa\s+si|que\s+pasa\s+si|por\s+qué|por\s+que|cómo\s+era|como\s+era|cómo\s+funciona|como\s+funciona)\b",
        "",
        (query or "").strip(),
        flags=re.IGNORECASE,
    )
    clean_q = re.sub(r"[¿?!¡]+", " ", clean_q).strip() or (query or "").strip()
    if not clean_q:
        return None

    api_url = (
        f"https://{lang}.wikipedia.org/w/api.php?"
        f"action=query&list=search&srlimit=3&format=json&srsearch={urllib.parse.quote(clean_q)}"
    )
    headers = {
        "User-Agent": "TikTokRadarEdutainmentVerifier/2.0 (Educational Fact-Checking; Python/urllib)"
    }
    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        hits = ((data.get("query") or {}).get("search")) or []
        if hits and isinstance(hits[0], dict) and hits[0].get("title"):
            return str(hits[0]["title"])
    except Exception as e:
        print(f"[EDU-RESEARCH] Aviso buscando tema '{clean_q}' ({lang}): {e}", flush=True)
    return None


def infer_pillar_for_topic(topic_text: str, explicit_genre: Optional[str] = None) -> str:
    """Infiere el pilar educativo E1..E4 a partir del tema o categoría solicitada."""
    g = (explicit_genre or "").upper().strip()
    if g in PILLAR_META:
        return g
    if g in ("E1", "SLOT_1"):
        return "E1_CIENCIA_CUERPO"
    if g == "E2":
        return "E2_HISTORIA_SUPERVIVENCIA"
    if g in ("E3", "TECH"):
        return "E3_INGENIERIA_MENTE"
    if g in ("E4", "SLOT_2", "CIENCIA"):
        return "E4_ESPACIO_PARADOJAS"

    low = (topic_text or "").lower()
    if any(w in low for w in ("imperio", "roma", "edad media", "siglo", "antigu", "19", "18", "15", "historia", "pompeya", "faraón", "guerra", "hundim", "submarino")):
        return "E2_HISTORIA_SUPERVIVENCIA"
    if any(w in low for w in ("planeta", "espacio", "agujero negro", "júpiter", "jupiter", "marte", "sol", "neptuno", "galaxia", "fosa", "océano", "abismo", "estrella")):
        return "E4_ESPACIO_PARADOJAS"
    if any(w in low for w in ("reactor", "motor", "traje", "máquina", "ingenier", "puente", "chip", "cámara anecoica", "psicolog", "placebo", "mente", "experimento")):
        return "E3_INGENIERIA_MENTE"
    return "E1_CIENCIA_CUERPO"


def _build_verified_edutainment_item(
    seed: Dict[str, Any],
    fetch_remote: bool = True,
    editorial_notes: Optional[str] = None,
    dossier: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    pillar = str(seed.get("pillar") or "E1_CIENCIA_CUERPO")
    p_meta = PILLAR_META.get(pillar, PILLAR_META["E1_CIENCIA_CUERPO"])
    fallback_facts = str(seed.get("verified_fallback_facts") or "").strip()
    clean_notes = " ".join((editorial_notes or str(seed.get("editorial_notes") or "")).split()).strip()

    require_evidence = seed.get("require_evidence", False)
    passages = []
    canonical_url = str(seed.get("link") or "")
    topic_terms = title_tokens(build_english_scholar_query(seed["title"])) | title_tokens(seed["title"])
    topic_terms -= {"qué", "cómo", "pasa", "pasaría", "puede", "pueden", "cuando", "cuándo",
                    "ocurre", "sucede", "explica", "funciona", "tiene", "sirve", "realmente", "del"}

    def add_passage(text, url, provider, heading=""):
        if not is_article_link(url) or not text or not provider:
            return False
        if require_evidence and not (topic_terms & title_tokens(heading + " " + text)):
            return False
        passages.append({"text": text, "url": url, "provider": provider})
        return True

    if fetch_remote:
        for lang in ("es", "en"):
            if seed.get("wiki_" + lang):
                result = fetch_wikipedia_verified_extract(str(seed["wiki_" + lang]), lang=lang)
                if result["ok"] and add_passage(result["extract"], result["url"], "Wikipedia " + lang,
                                                 result.get("canonical_title", "")):
                    canonical_url = result["url"]
                    break
        if clean_notes and dossier is None:
            sup_q = search_wikipedia_for_query(f"{seed.get('title', '')} {clean_notes[:120]}", lang="es")
            if sup_q and sup_q != seed.get("wiki_es"):
                result = fetch_wikipedia_verified_extract(sup_q, lang="es", max_chars=1600)
                if result["ok"]:
                    add_passage(result["extract"], result["url"], "Wikipedia es", result.get("canonical_title", ""))

    fetched_ok = bool(passages)
    combined_text = " ".join([fallback_facts, *(p["text"] for p in passages)]).strip()
    if not canonical_url and not require_evidence and seed.get("wiki_es"):
        wiki_slug = str(seed["wiki_es"]).replace(" ", "_")
        canonical_url = f"https://es.wikipedia.org/wiki/{urllib.parse.quote(wiki_slug)}"

    authority = str(seed.get("authority") or p_meta["badge_prefix"])
    title = str(seed.get("title") or "¿Qué ocurre realmente detrás de este fenómeno extremo?")
    t_id = str(seed.get("topic_id") or slugify_topic(title))

    # Enriquecimiento académico obligatorio (ecosistema Google Scholar: SerpApi/OpenAlex/PubMed/SemanticScholar)
    scholar_dossier = dossier if dossier is not None else fetch_scholar_dossier(
        topic_title=title,
        topic_id=t_id,
        wiki_en=str(seed.get("wiki_en") or ""),
        fallback_authority=authority,
        fallback_facts=fallback_facts or combined_text,
        fetch_remote=fetch_remote,
    )
    if scholar_dossier.get("papers_count", 0) > 0:
        fetched_ok = True
        top_p = scholar_dossier.get("top_paper") or {}
        if top_p.get("url"):
            canonical_url = str(top_p["url"])
        acad_ctx = str(scholar_dossier.get("combined_academic_context") or "").strip()
        if acad_ctx:
            combined_text = f"{combined_text}\n\n{acad_ctx}".strip()

    if require_evidence:
        for paper in scholar_dossier.get("papers") or []:
            if len(str(paper.get("abstract") or "").strip()) >= 30:
                add_passage(paper["abstract"], paper.get("url") or "", paper.get("provider"), paper.get("title", ""))
        if not passages:
            raise ScriptReviewError(f"Sin evidencia con enlace y pasaje pertinente para el tema manual «{title}».")
        canonical_url = passages[0]["url"]
        authority = passages[0]["provider"]
        combined_text = " ".join(row["text"] for row in passages)
        fetched_ok = True
    elif dossier is not None and dossier.get("papers"):
        # In series production the researcher has selected literal evidence from
        # distinct papers. Keep each quote paired with its own source in the audit.
        academic_passages = [
            {"text": p["evidence"], "url": p["url"], "provider": p["provider"]}
            for p in dossier["papers"] if p.get("evidence") and p.get("provider") and is_article_link(p.get("url", ""))
        ]
        if academic_passages:
            passages = academic_passages + passages

    facts = extract_verified_receipt_facts(combined_text or title, title="" if require_evidence else title, source=authority)

    # Extraer unidades científicas extra frecuentes en Edutainment (°C, atm, bares, decibelios, G, metros, años, días, %)
    sci_nums = re.findall(
        r"\b\d+(?:[.,]\d+)?\s*(?:°C|grados\s+Celsius|atmósferas|bares|decibelios|dB|kilómetros\s+por\s+hora|km/h|metros|kilómetros|milisegundos|segundos|horas|días|años|millones|G|%|kHz)(?:\b|(?=\s|[.,;:!?)']|$))",
        combined_text,
        flags=re.IGNORECASE,
    )
    merged_nums: List[str] = list(facts.get("numbers") or [])
    seen_low = {n.lower() for n in merged_nums}
    for sn in sci_nums:
        c_sn = re.sub(r"\s+", " ", sn).strip()
        if c_sn.lower() not in seen_low:
            seen_low.add(c_sn.lower())
            merged_nums.append(c_sn)
        if len(merged_nums) >= 8:
            break

    world_kind = str(seed.get("world_kind") or p_meta["world_kind"])
    brick_plaque = str(scholar_dossier.get("brick_plaque") or authority.split("·")[0].strip().upper()[:22])
    if require_evidence:
        brick_plaque = authority
    use_reviewed_script = bool(seed.get("reviewed_script") and not clean_notes)
    if use_reviewed_script:
        brick_plaque = seed.get("reviewed_authority") or authority
        canonical_url = seed["reviewed_sources"][0]
    return {
        "content_mode": "edutainment_3d_npc",
        "visual_style": "blocky_scholar_cinema",
        "topic_id": t_id,
        **({"evidence_passages": passages} if require_evidence or dossier is not None and passages else {}),
        "reviewed_script": seed.get("reviewed_script", "") if use_reviewed_script else "",
        "reviewed_sources": seed.get("reviewed_sources", []) if use_reviewed_script else [],
        "editorial_notes": clean_notes,
        "pillar": pillar,
        "genre": pillar,
        "genre_label": p_meta["label"],
        "soundtrack_genre": p_meta["soundtrack_genre"],
        "world_kind": world_kind,
        "npc_suit": p_meta["npc_suit"],
        "npc_scenario_en": str(
            seed.get("npc_scenario_en")
            or f"expressive Lego-inspired rounded blocky toy character in {p_meta['npc_suit']} experiencing '{title}' inside a vibrant 3D cutaway toy diorama"
        ),
        "title": title,
        "curiosity_question": title,
        "source_name": brick_plaque if scholar_dossier.get("papers_count", 0) > 0 else authority,
        "brick_plaque": brick_plaque,
        "scholar_dossier": scholar_dossier,
        "verification_badge": f"✓ ESTUDIO · {brick_plaque}",
        "link": canonical_url,
        "summary": (fallback_facts or combined_text)[:320],
        "summary_full": (combined_text or fallback_facts)[:1800],
        "article_text": (combined_text or fallback_facts)[:4600],
        "extracted_numbers": merged_nums,
        "receipt_quote": facts["receipt_quote"],
        "highlight_phrase": facts["highlight_phrase"],
        "technical_cause": facts["technical_cause"] or fallback_facts[:180],
        "fetched_ok": fetched_ok,
        "score": 98.0,
        "timestamp": time.time(),
    }


def research_manual_curiosity(
    custom_topic: str,
    pillar_hint: Optional[str] = None,
    fetch_remote: bool = True,
    editorial_notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Investiga cualquier tema pedido manualmente por el usuario:
    1. Si coincide estrechamente con un tema curado, aprovecha su base verificada + Wikipedia en vivo.
    2. Si es un tema libre nuevo, busca en Wikipedia ES/EN el artículo científico/histórico real,
       descarga el extracto verificado y arma el expediente factual para el NPC 3D.
    """
    clean_topic = " ".join((custom_topic or "").split()).strip()
    if not clean_topic:
        raise ValueError("El tema manual no puede estar vacío.")

    # 1. Revisar si coincide fuertemente con el banco curado
    q_tokens = title_tokens(clean_topic)
    best_seed: Optional[Dict[str, Any]] = None
    best_overlap = 0.0
    for seed in CURATED_VERIFIED_TOPICS:
        s_tokens = title_tokens(f"{seed['title']} {seed.get('wiki_es', '')}")
        if q_tokens and s_tokens:
            ov = len(q_tokens.intersection(s_tokens)) / max(1, min(len(q_tokens), len(s_tokens)))
            if ov > best_overlap:
                best_overlap = ov
                best_seed = seed

    if best_seed and best_overlap >= 0.55:
        merged_seed = dict(best_seed)
        merged_seed["title"] = clean_topic
        if merged_seed["title"] != best_seed["title"] or editorial_notes:
            merged_seed.pop("reviewed_script", None)
        if not merged_seed.get("reviewed_script"):
            merged_seed["require_evidence"] = True
            merged_seed.pop("verified_fallback_facts", None)
        merged_seed["topic_id"] = f"manual_{slugify_topic(clean_topic)}"
        if pillar_hint:
            merged_seed["pillar"] = infer_pillar_for_topic(clean_topic, pillar_hint)
        return _build_verified_edutainment_item(
            merged_seed,
            fetch_remote=fetch_remote,
            editorial_notes=editorial_notes,
        )

    # 2. Búsqueda abierta verificada en Wikipedia ES -> EN
    pillar = infer_pillar_for_topic(clean_topic, pillar_hint)
    p_meta = PILLAR_META.get(pillar, PILLAR_META["E1_CIENCIA_CUERPO"])
    wiki_es_title = search_wikipedia_for_query(clean_topic, lang="es") if fetch_remote else None
    wiki_en_title = None
    if fetch_remote and not wiki_es_title:
        wiki_en_title = search_wikipedia_for_query(clean_topic, lang="en")

    formatted_title = clean_topic
    if not formatted_title.startswith("¿") and any(
        formatted_title.lower().startswith(p) for p in ("que ", "qué ", "como ", "cómo ", "por que", "por qué")
    ):
        formatted_title = f"¿{formatted_title.rstrip('?')}?"

    authority_label = f"Wikipedia · {wiki_es_title or wiki_en_title}" if (wiki_es_title or wiki_en_title) else p_meta["badge_prefix"]
    dynamic_seed: Dict[str, Any] = {
        "topic_id": f"manual_{slugify_topic(clean_topic)}",
        "pillar": pillar,
        "title": formatted_title,
        "wiki_es": wiki_es_title or clean_topic,
        "wiki_en": wiki_en_title or "",
        "authority": authority_label[:44],
        "world_kind": p_meta["world_kind"],
        "require_evidence": True,
    }
    return _build_verified_edutainment_item(
        dynamic_seed,
        fetch_remote=fetch_remote,
        editorial_notes=editorial_notes,
    )


def select_verified_curiosity(
    genre_or_slot: Optional[str] = None,
    rank_index: int = 0,
    custom_topic: Optional[str] = None,
    fetch_remote: bool = True,
    history_path: Optional[Path] = None,
    entregas_dir: Optional[Path] = None,
    editorial_notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Punto de entrada principal del Investigador Educativo Verificado:
    - Si `custom_topic` está presente, investiga ese tema exacto con respaldo enciclopédico real.
    - Si es automático, filtra temas ya producidos para no repetir jamás hasta agotar el banco
      y elige el mejor candidato del pilar o slot horario correspondiente.
    """
    raw_key = (genre_or_slot or "AUTO").upper().strip()
    series = {"SLOT_1": "paradoja", "SLOT_2": "ingenieria", "TECH": "ingenieria",
              "CIENCIA": "paradoja", "E3": "ingenieria", "E3_INGENIERIA_MENTE": "ingenieria",
              "E4": "paradoja", "E4_ESPACIO_PARADOJAS": "paradoja"}.get(raw_key)
    if series or raw_key == "AUTO" and (not custom_topic or re.search(
        r"paradoj|ingenier|cohete|avión|avion|máquina|motor|cómo funciona", custom_topic, re.I)):
        from serie_educativa import research
        used = load_used_topics(history_path=history_path, entregas_dir=entregas_dir)
        if not series:
            series = ("ingenieria" if custom_topic and not re.search(r"paradoj", custom_topic, re.I)
                      else "paradoja" if custom_topic else
                      min(("paradoja", "ingenieria"), key=lambda k: sum(t.startswith(k + "_") for t in used["used_ids"])))
        return research(series, custom_topic, rank_index, used, fetch_remote, editorial_notes)
    if custom_topic and custom_topic.strip():
        return research_manual_curiosity(
            custom_topic=custom_topic,
            pillar_hint=genre_or_slot,
            fetch_remote=fetch_remote,
            editorial_notes=editorial_notes,
        )

    raw_key = (genre_or_slot or "AUTO").upper().strip()
    if raw_key == "SLOT_1":
        allowed_pillars = ["E1_CIENCIA_CUERPO", "E2_HISTORIA_SUPERVIVENCIA"]
    elif raw_key in ("SLOT_2", "TECH", "CIENCIA"):
        allowed_pillars = ["E4_ESPACIO_PARADOJAS", "E3_INGENIERIA_MENTE"]
    elif raw_key in ("E1", "E1_CIENCIA_CUERPO", "G1", "G1_AVIACION", "G1_AVIACION_CATASTROFES"):
        allowed_pillars = ["E1_CIENCIA_CUERPO"]
    elif raw_key in ("E2", "E2_HISTORIA_SUPERVIVENCIA", "G2", "G2_CIBERATAQUES_HACKERS"):
        allowed_pillars = ["E2_HISTORIA_SUPERVIVENCIA"]
    elif raw_key in ("E3", "E3_INGENIERIA_MENTE", "G3", "G3_IA_ROBOTICA"):
        allowed_pillars = ["E3_INGENIERIA_MENTE"]
    elif raw_key in ("E4", "E4_ESPACIO_PARADOJAS", "G4", "G4_ESPACIO_CIENCIA"):
        allowed_pillars = ["E4_ESPACIO_PARADOJAS"]
    else:
        allowed_pillars = list(PILLAR_META.keys())

    used_state = load_used_topics(history_path=history_path, entregas_dir=entregas_dir)
    pool = [t for t in CURATED_VERIFIED_TOPICS if t["pillar"] in allowed_pillars]
    if not pool:
        pool = list(CURATED_VERIFIED_TOPICS)

    # Intercalar equitativamente si hay múltiples pilares en el slot (ej. E1, E2, E1, E2...)
    if len(allowed_pillars) > 1:
        by_p: Dict[str, List[Dict[str, Any]]] = {p: [t for t in pool if t["pillar"] == p] for p in allowed_pillars}
        interleaved: List[Dict[str, Any]] = []
        max_len = max((len(v) for v in by_p.values()), default=0)
        for i in range(max_len):
            for p in allowed_pillars:
                if i < len(by_p[p]):
                    interleaved.append(by_p[p][i])
        pool = interleaved

    fresh = [
        t for t in pool
        if not is_topic_already_used(t["topic_id"], t["title"], used_state)
    ]
    candidates = fresh if fresh else pool
    chosen_seed = candidates[rank_index % len(candidates)]
    return _build_verified_edutainment_item(
        chosen_seed,
        fetch_remote=fetch_remote,
        editorial_notes=editorial_notes,
    )


def get_daily_4_edutainment_pillars(
    fetch_remote: bool = False,
    history_path: Optional[Path] = None,
    entregas_dir: Optional[Path] = None,
) -> Dict[str, Dict[str, Any]]:
    """Devuelve 1 curiosidad verificada fresca para cada uno de los 4 pilares E1..E4."""
    out: Dict[str, Dict[str, Any]] = {}
    for p_key in PILLAR_META:
        out[p_key] = select_verified_curiosity(
            genre_or_slot=p_key,
            rank_index=0,
            fetch_remote=fetch_remote,
            history_path=history_path,
            entregas_dir=entregas_dir,
        )
    return out


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="TikTok Radar · Investigador de Curiosidades Verificadas 3D")
    parser.add_argument("--pillar", type=str, default="AUTO", help="E1, E2, E3, E4, SLOT_1, SLOT_2 o AUTO")
    parser.add_argument("--topic", type=str, default=None, help="Tema o pregunta manual para investigar y verificar")
    parser.add_argument("--rank", type=int, default=0, help="Índice de candidato fresco")
    args = parser.parse_args()

    item = select_verified_curiosity(
        genre_or_slot=args.pillar,
        rank_index=args.rank,
        custom_topic=args.topic,
        fetch_remote=True,
    )
    print(f"=== TEMA VERIFICADO SELECCIONADO [{item['genre_label']}] ===")
    print(f"  ID:          {item['topic_id']}")
    print(f"  Pregunta:    {item['title']}")
    print(f"  Verificación:{item['verification_badge']}")
    print(f"  Fuente URL:  {item['link']}")
    print(f"  Cifras:      {', '.join(item['extracted_numbers'][:6])}")
    print(f"  Extracto:    {item['article_text'][:280]}...")
