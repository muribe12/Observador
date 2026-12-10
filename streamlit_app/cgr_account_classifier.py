"""Classify SICOP procedures into CGR expense sub-accounts (objeto del gasto).

The classifier is rule based so every assignment can be audited. A procedure
description is first reduced to its main *action* (purchase, construction,
maintenance or rental) and then to its *object*. Each rule returns a level-3
account code (for example ``1.08.05``) with a confidence level.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import numpy as np

HIGH = "Alta"
MEDIUM = "Media"
LOW = "Baja"
UNCLASSIFIED = "Sin clasificar"


@dataclass(frozen=True)
class Rule:
    name: str
    code: str
    confidence: str
    pattern: re.Pattern


def _rule(name: str, code: str, confidence: str, pattern: str) -> Rule:
    return Rule(name, code, confidence, re.compile(pattern))


@dataclass(frozen=True)
class Classification:
    code: str | None
    confidence: str
    rule: str


def normalize_text(text: object) -> str:
    """Lowercase, remove accents and collapse non-alphanumeric characters."""
    if text is None or (not isinstance(text, str) and pd.isna(text)):
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text).lower())
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", without_accents).strip()


ACTION_PATTERNS = {
    "purchase": re.compile(
        r"\b(compra\w*|adquisicion\w*|adquirir|suministro\w*|dotacion|venta|provision)\b"
    ),
    "build": re.compile(
        r"\b(construccion|construir|(?<!mano de )obra|obras|ampliacion|remodelacion|rehabilitacion|"
        r"reconstruccion|renovacion(?! (anual|de (licencia|soporte|suscripcion|contrato|"
        r"poliza|seguro)))|mejoramiento|mejora(?! continua)|mejoras|colocacion|habilitacion|"
        r"reforzamiento|sustitucion|instalacion|demolicion|edificacion|terminacion|"
        r"culminacion|aportes? en especie|etapa)\b"
    ),
    "maintenance": re.compile(
        r"\b(mantenimiento\w*|reparacion\w*|reparar|repara|reacondicionamiento|"
        r"restauracion|conservacion|revision (tecnica|mecanica|preventiva|periodica)|"
        r"servicio tecnico|soporte|calibracion|"
        r"bacheo|reemplazo|lavado|pintura|impermeabilizacion|sellado)\b"
    ),
    "rental": re.compile(r"\b(alquiler\w*|arrendamiento\w*|renta)\b"),
}

RENTAL_RULES = [
    _rule("alquiler computo", "1.01.03", HIGH,
          r"\b(computo|computador\w*|impresora\w*|servidor\w*|laptop|equipo informatico)\b"),
    _rule("alquiler telecomunicaciones", "1.01.04", HIGH,
          r"\b(radio\w*|telecomunicacion\w*|frecuencia\w*|antena\w*|repetidor\w*|enlace\w*)\b"),
    _rule("alquiler inmuebles", "1.01.01", HIGH,
          r"\b(edificio\w*|local\w*|terreno\w*|oficina\w*|inmueble\w*|bodega\w*|parqueo\w*|"
          r"salon\w*|instalacion\w*|casa|lote\w*|auditorio\w*|espacio\w*|estacionamiento\w*|"
          r"planta fisica)\b"),
    _rule("alquiler maquinaria y equipo", "1.01.02", HIGH,
          r"\b(maquinaria|equipo\w*|vehiculo\w*|camion\w*|retroexcavadora\w*|tractor\w*|"
          r"mobiliario|cabina\w*|silla\w*|toldo\w*|tarima\w*|carpa\w*|escenario\w*|sonido|"
          r"contenedor\w*|volqueta\w*|vagoneta\w*|grua\w*|fotocopiadora\w*|bus|buses|"
          r"servicio sanitario\w*|bano\w* portatil\w*|mesa\w*|toldo|pantalla\w*|valla\w*|"
          r"generador\w*|planta\w* electrica\w*|luces|iluminacion)\b"),
]
RENTAL_DEFAULT = _rule("alquiler otros", "1.01.99", MEDIUM, r".")

BUILD_RULES = [
    _rule("obra urbanistica", "5.02.06", HIGH,
          r"\b(parque\w*|plaza\w*|plazoleta\w*|bulevar\w*|zona\w* verde\w*|area\w* verde\w*|"
          r"juegos infantiles|cancha\w*|skate|mirador\w*|sendero\w*|espacio\w* publico\w*|"
          r"mobiliario urbano|gimnasio\w* al aire|ejercicio\w* al aire|rotonda\w*|"
          r"parque lineal|monumento\w*|paisajismo)\b"),
    _rule("via de comunicacion", "5.02.02", HIGH,
          r"\b(calle\w*|camino\w*|carretera\w*|vial|viales|asfalt\w*|bacheo|pavimento\w*|"
          r"pavimentacion|carpeta asfaltica|ruta\w*|cuneta\w*|puente\w*|acera\w*|"
          r"cordon y cano|ciclovia\w*|paso\w* peatonal\w*|rampa\w*|vado\w*|recarpeteo|"
          r"lastreado|sobrecapa|via|vias|bahia\w*|marginal\w*|alcantarillas?)\b"),
    _rule("instalaciones y redes", "5.02.07", MEDIUM,
          r"\b(iluminacion|alumbrado|luminaria\w*|electric\w*|electromecanic\w*|bombeo|"
          r"planta\w* de tratamiento|sistema\w* (de )?(agua|riego|drenaje|aguas|climatizacion|"
          r"aire|incendio|deteccion|videovigilancia|cctv|seguridad|alarma|energia solar|"
          r"bombeo)|paneles? solares?|fotovoltaic\w*|fibra optica|cableado|tanque\w*|pozo\w*|"
          r"acueducto\w*|alcantarill\w*|tuberia\w*|colector\w*|pluvial\w*|drenaje\w*|"
          r"hidrante\w*|semaforo\w*|ascensor\w*|elevador\w*|aire acondicionado|"
          r"climatizacion|subestacion\w*)\b"),
    _rule("edificio", "5.02.01", MEDIUM,
          r"\b(edificio\w*|salon\w*|escuela\w*|colegio\w*|biblioteca\w*|techo\w*|cubierta\w*|"
          r"cielo\w*|oficina\w*|bodega\w*|planta fisica|aula\w*|gimnasio\w*|cecudi\w*|casa|"
          r"bano\w*|servicio\w* sanitario\w*|cocina\w*|comedor\w*|mercado\w*|cementerio\w*|"
          r"boveda\w*|nicho\w*|kiosko\w*|estacion\w*|ebais|delegacion\w*|muro\w*|"
          r"cerramiento\w*|tapia\w*|cerca\w*|malla\w*|centro\w* (de|comunal|cultural|diurno|"
          r"infantil|civico|deportivo|de acopio)|iglesia\w*|teatro\w*|polideportivo\w*|"
          r"vestidor\w*|graderia\w*|parqueo\w*|estacionamiento\w*|garita\w*|caseta\w*|"
          r"plantel\w*|taller\w*|sede\w*|inmueble\w*|edificacion\w*|local\w*|cen ?cinai)\b"),
]
BUILD_DEFAULT = Rule("construccion otras", "5.02.99", LOW, re.compile("."))

MAINTENANCE_RULES = [
    _rule("mantenimiento maquinaria (marca)", "1.08.04", MEDIUM,
          r"\b(case|jcb|caterpillar|komatsu|john deere|stihl|kubota|bobcat|hitachi|"
          r"new holland|dynapac|bomag|grader|motoguadana\w*|guadana\w*|gata\w* "
          r"hidroneumatica\w*|baldeadora\w*|batidora\w*|mezcladora\w*|revolvedora\w*|"
          r"vibrador\w*|almeja|aditamento\w*|dulevo)\b"),
    _rule("mantenimiento equipo de transporte (marca)", "1.08.05", HIGH,
          r"\b(toyota|hino|mitsubishi|nissan|isuzu|hyundai|daihatsu|kia|ford|chevrolet|honda|"
          r"yamaha|suzuki|kenworth|freightliner|international|mack|volvo|mercedes|hilux|"
          r"rush|prado|doble cabina|land cruiser|fuso|jac|foton|dongfeng|jmc|sinotruk|"
          r"shacman|peterbilt|mazda|subaru|jeep|dodge|renault|peugeot|volkswagen|iveco|"
          r"scania)\b"),
    _rule("mantenimiento equipo de transporte", "1.08.05", HIGH,
          r"\b(vehiculo\w*|camion\w*|vagoneta\w*|pick ?up|motocicleta\w*|moto|bicicleta\w*|"
          r"recolector\w*|ambulancia\w*|patrulla\w*|bus|buses|microbus|automovil\w*|flotilla|"
          r"llanta\w*|alineamiento|balanceo|"
          r"frenos?|carroceria|montacarga\w*|cuadraciclo\w*|furgon|trailer|remolque|grua\w*|"
          r"lancha\w*|taller\w* (mecanic\w*|automotriz)|mecanica (automotriz|general)|"
          r"latoneria|motor|transmision|embrague|suspension|revision tecnica vehicular|rtv)\b"),
    _rule("mantenimiento unidad con placa", "1.08.05", MEDIUM,
          r"\b(unidad\w* (sm|placa|\d)\w*|sm ?\d{3,5}|placa\w*)\b"),
    _rule("mantenimiento maquinaria", "1.08.04", HIGH,
          r"\b(tractor\w*|retroexcavadora\w*|excavadora\w*|motoniveladora\w*|niveladora\w*|"
          r"rodillo\w*|cargador\w*|compactadora\w*|back ?hoe|bobcat|maquinaria|equipo\w* "
          r"pesado\w*|planta\w* electrica\w*|generador\w*|compresor\w*|motosierra\w*|"
          r"desbrozadora\w*|soldadora\w*|hidrolavadora\w*|bomba\w*|motobomba\w*|"
          r"cortadora\w*|barredora\w*|chipeadora\w*|trituradora\w*|hidrovaciador\w*|"
          r"cisterna\w*|equipo\w* de (produccion|taller)|maquina\w*|podadora\w*|"
          r"sopladora\w*)\b"),
    _rule("mantenimiento computo", "1.08.08", HIGH,
          r"\b(computo|computador\w*|impresora\w*|servidor\w*|software|sistema\w* "
          r"(informatic\w*|de informacion)|ups|switch|router|firewall|laptop|portatil\w*|"
          r"scanner|escaner|multifuncional\w*|red\w* de datos|cableado estructurado|"
          r"equipo\w* (informatico|tecnologico)\w*|plotter|licencia\w*|plataforma\w*|"
          r"autogestion|aplicacion\w*|app|oracle|microsoft|autocad|arcgis|adobe|antivirus|"
          r"vmware|fortinet|veeam)\b"),
    _rule("mantenimiento comunicacion", "1.08.06", MEDIUM,
          r"\b(radio\w*|telefon\w*|comunicacion\w*|antena\w*|central\w* telefonica\w*|"
          r"repetidor\w*|megafono\w*|sonido|audiovisual\w*|proyector\w*|pantalla\w*|"
          r"camara\w*|cctv|videovigilancia)\b"),
    _rule("mantenimiento mobiliario y oficina", "1.08.07", MEDIUM,
          r"\b(mobiliario|silla\w*|escritorio\w*|archivador\w*|archivos? (movil\w*|rodante\w*|"
          r"metalico\w*)|fotocopiadora\w*|aire acondicionado|"
          r"equipo\w* de oficina|persiana\w*|cortina\w*|refrigeradora\w*|microondas|mueble\w*|"
          r"casillero\w*|estante\w*|abanico\w*|ventilador\w*|dispensador\w*|caja\w* fuerte)\b"),
    _rule("mantenimiento vias", "1.08.02", HIGH,
          r"\b(calle\w*|camino\w*|carretera\w*|via|vias|vial|viales|bacheo|asfalt\w*|cuneta\w*|"
          r"puente\w*|acera\w*|cordon y cano|senalizacion vial|demarcacion|alcantarilla\w*|"
          r"vado\w*|ciclovia\w*|lastre\w*|pavimento\w*|ruta\w*)\b"),
    _rule("mantenimiento edificios", "1.08.01", MEDIUM,
          r"\b(edificio\w*|inmueble\w*|techo\w*|cubierta\w*|pintura|impermeabilizacion|canoa\w*|"
          r"oficina\w*|salon\w*|centro\w*|escuela\w*|biblioteca\w*|cementerio\w*|mercado\w*|"
          r"plantel\w*|bodega\w*|local\w*|casa|bano\w*|servicio\w* sanitario\w*|fontaner\w*|"
          r"cielo\w*|piso\w*|puerta\w*|ventana\w*|cerca\w*|muro\w*|sede|cocina\w*|comedor\w*|"
          r"gimnasio\w*|cecudi\w*|delegacion\w*|edificacion\w*|infraestructura|estructura\w*|"
          r"tapia\w*)\b"),
    _rule("mantenimiento instalaciones y obras", "1.08.03", MEDIUM,
          r"\b(parque\w*|plaza\w*|zona\w* verde\w*|jardin\w*|cancha\w*|juegos infantiles|"
          r"alumbrado|luminaria\w*|iluminacion|electric\w*|pozo\w*|planta\w* de tratamiento|"
          r"semaforo\w*|sistema\w*|drenaje\w*|tragante\w*|alcantarillado|pluvial\w*|"
          r"hidrante\w*|fuente\w*|tanque\w*|acueducto\w*|tuberia\w*|red|redes|"
          r"mobiliario urbano|parada\w*|ascensor\w*|elevador\w*|porton\w*|portones|"
          r"skate\w*)\b"),
    _rule("mantenimiento activo institucional (flotilla)", "1.08.05", LOW,
          r"\bactivos?\b.*\b(ot|orden de trabajo)\b|\bot\b \d+"),
]
MAINTENANCE_DEFAULT = Rule("mantenimiento otros equipos", "1.08.99", LOW, re.compile("."))

SERVICE_RULES = [
    _rule("capacitacion", "1.07.01", HIGH,
          r"\b(capacitacion\w*|curso\w*|talleres? (de|para|sobre|virtuales?)|talleres|clases?|seminario\w*|congreso\w*|"
          r"diplomado\w*|adiestramiento|formacion|charla\w*|conferencia\w*|actualizacion "
          r"profesional|matricula\w*|certificacion\w* (de|del) personal|entrenamiento)\b"),
    _rule("seguros", "1.06.01", HIGH,
          r"\b(seguro\w*|poliza\w*|aseguramiento|riesgos del trabajo)\b"),
    _rule("publicacion oficial", "1.03.01", HIGH,
          r"\b(publicacion\w* (en|a) (la )?gaceta|la gaceta|gaceta|edicto\w*|diario oficial|"
          r"avisos? (en|de) prensa|suscripcion\w*|publicacion\w* (de|en) (aviso|edicto|prensa|"
          r"periodico|diario)\w*)\b"),
    _rule("publicidad", "1.03.02", HIGH,
          r"\b(publicidad|propaganda|campana\w*|divulgacion|pauta\w*|spot\w*|"
          r"medios de comunicacion|redes sociales|vallas?|material promocional|"
          r"posicionamiento|comunicacion institucional|difusion|medio\w* (de )?(tv|televis\w*|"
          r"radial\w*|escrito\w*|digital\w*)|televisora\w*|emisora\w*)\b"),
    _rule("impresion", "1.03.03", HIGH,
          r"\b(impresion\w*|encuadernacion|fotocopia\w*|impresos?|imprenta|rotulacion|"
          r"reproduccion|material impreso|diseno grafico)\b"),
    _rule("transporte de bienes", "1.03.04", MEDIUM,
          r"\b(flete\w*|acarreo\w*|transporte de (materiales|bienes|mercaderia|equipo|"
          r"maquinaria|carga)|mudanza\w*|traslado de (equipo|mobiliario|archivo\w*|bienes|"
          r"materiales))\b"),
    _rule("servicios financieros y comerciales", "1.03.06", MEDIUM,
          r"\b(comision\w*|servicios? bancario\w*|recaudacion|cobro electronico|datafono\w*)\b"),
    _rule("transferencia electronica", "1.03.07", MEDIUM,
          r"\b(firma\w* digital\w*|certificado\w* digital\w*|sinpe|facturacion electronica|"
          r"plataforma\w* de pago\w*|dominio\w*|hosting|nube|correo electronico|sms|"
          r"mensajeria de texto|pasarela\w*|certificado\w* (ssl|de seguridad))\b"),
    _rule("servicios medicos", "1.04.01", HIGH,
          r"\b(servicio\w* (medico\w*|de salud)|medic[oa]s?|laboratorio\w* clinico\w*|"
          r"examen\w*|psicolog\w*|odontolog\w*|analisis clinico\w*|vacunacion|castracion\w*|"
          r"esterilizacion\w*|clinica\w*|ocupacional\w*|veterinari[oa]\w*|toxicolog\w*|"
          r"valoracion\w* medica\w*|terapeutic\w*|terapia\w*)\b"),
    _rule("servicios juridicos", "1.04.02", HIGH,
          r"\b(abogad\w*|juridic\w*|notari\w*|asesoria legal|escritura\w*|legal\b|"
          r"patrocinio legal|criminolog\w*)\b"),
    _rule("ingenieria y arquitectura", "1.04.03", HIGH,
          r"\b(ingenieri\w*|arquitect\w*|planos|topograf\w*|inspeccion de obra|estudio\w* de "
          r"suelos|geotecnic\w*|diseno\w* (estructural|electromecanico|electrico|hidraulico|"
          r"pluvial|de obra|de proyecto|constructivo)\w*|catastro|peritaje\w*|avaluo\w*|"
          r"ingeniero\w*|estudio\w* hidrolog\w*|estudio\w* hidraulic\w*|fiscalizacion de "
          r"obra|inspeccion\w*|diseno\w*|laboratorio\w* de suelos|ensayos? de|"
          r"control de calidad)\b"),
    _rule("desarrollo de sistemas", "1.04.05", HIGH,
          r"\b(desarrollo\w* de (sistema|software|aplicacion|plataforma|sitio|pagina)\w*|"
          r"aplicacion\w* movil\w*|aplicativo\w*|plataforma\w* digital\w*|pagina\w* web|"
          r"sitio\w* web|ciberseguridad|migracion de|base\w* de datos|erp|"
          r"implementacion de (sistema|software|plataforma)\w*|sistema\w* de (informacion|"
          r"gestion)\w*|soporte\w* (de|a) (sistema|software)\w*)\b"),
    _rule("economicas y sociales", "1.04.04", MEDIUM,
          r"\b(economic\w*|encuesta\w*|diagnostico\w*|politica\w* (cantonal|publica|local)\w*|"
          r"plan\w* (estrategico|de desarrollo|regulador|cantonal)\w*|actuarial|auditoria\w*|"
          r"contabilidad|estudio\w* (de mercado|tarifario|social|economico|financiero)\w*|"
          r"sociolog\w*|antropolog\w*|trabajo social|consultoria\w*|asesoria\w*|"
          r"investigacion\w*|evaluacion\w* (de impacto|institucional)|estudio\w* ambiental\w*|"
          r"ordenamiento territorial)\b"),
    _rule("servicios generales", "1.04.06", HIGH,
          r"\b(limpieza|aseo|vigilancia|seguridad privada|jardiner\w*|chapea\w*|poda\w*|"
          r"zonas? verdes?|fumigacion|control de plagas|recoleccion|recolecc\w*|desechos?|"
          r"residuos?|basura|disposicion final|tratamiento de residuos|conserjeria|tala|"
          r"corta de arboles|lavado de|desinfeccion|vigilantes?|oficiales de seguridad|"
          r"servicios? de seguridad|seguridad y vigilancia|custodia|trituracion de "
          r"documentos|destruccion de documentos)\b"),
    _rule("servicios de apoyo y espectaculos", "1.04.99", MEDIUM,
          r"\b(tercerizacion|outsourcing|logistica|organizacion de|produccion de (evento|video|"
          r"audiovisual)\w*|fotograf\w*|filmacion|video|traduccion|interprete\w*|lenguaje de "
          r"senas|animacion|show|artista\w*|concierto\w*|musica\w*|payaso\w*|espectaculo\w*|"
          r"presentacion\w* artistica\w*|danza\w*|grupo\w* musical\w*|servicios? de apoyo|"
          r"servicios? de gestion|artistic\w*|transitarte|teatro|murales?|productor\w*|"
          r"produccion|logistic\w*|secretariado)\b"),
    _rule("servicios profesionales genericos", "1.04.99", LOW,
          r"\bservicios? (profesionales|tecnicos)\b"),
    _rule("transporte de personas", "1.05.01", HIGH,
          r"\b(servicio\w* de transporte|transporte (de|para) (personas|estudiantes|"
          r"adultos?|participantes|funcionarios|pasajeros)|alquiler de bus|buseta\w*|"
          r"pasajes?|tiquete\w* terrestre\w*)\b"),
    _rule("viaticos y alojamiento", "1.05.02", MEDIUM,
          r"\b(viatico\w*|hospedaje|alojamiento|hotel\w*)\b"),
    _rule("transporte en el exterior", "1.05.03", HIGH,
          r"\b(tiquete\w* aereo\w*|boleto\w* aereo\w*|pasaje\w* aereo\w*|transporte en el "
          r"exterior)\b"),
    _rule("actividades protocolarias y sociales", "1.07.02", MEDIUM,
          r"\b(actividad\w* (protocolaria|social|recreativa|cultural|navidena|deportiva|"
          r"comunal)\w*|navidena\w*|navidad|festival\w*|fiesta\w*|celebracion\w*|"
          r"aniversario\w*|homenaje\w*|agasajo\w*|premio\w*|trofeo\w*|medalla\w*|feria\w*|"
          r"carnaval\w*|desfile\w*|pasacalle\w*|tamalada|bingo|patrocinio\w*|evento\w*|"
          r"almuerzo\w*|desayuno\w*|cena\w*|refrigerio\w*|coffee|catering|banquete\w*|"
          r"servicio\w* de alimentacion|alimentacion para|efemerides|semana santa|"
          r"dia del (padre|nino|madre|adulto)\w*|antorcha|prehospitalari\w*)\b"),
    _rule("impuestos y derechos", "1.09.99", LOW,
          r"\b(pago de (impuesto\w*|marchamo\w*|derechos? de circulacion)|marchamo\w*|"
          r"derechos? de circulacion)\b"),
    _rule("servicios de agua", "1.02.01", MEDIUM,
          r"\b(servicio\w* de agua|suministro\w* de agua potable|alcantarillado sanitario)\b"),
    _rule("servicios de energia", "1.02.02", MEDIUM,
          r"\b(energia electrica|consumo\w* electric\w*|servicio\w* electric\w*)\b"),
    _rule("servicio de correo", "1.02.03", MEDIUM,
          r"\b(servicio\w* de correo|mensajeria|courier|envio\w* de correspondencia)\b"),
    _rule("telecomunicaciones", "1.02.04", MEDIUM,
          r"\b(telecomunicacion\w*|telefonia|internet|enlace\w* de datos|datos moviles|"
          r"plan\w* celular\w*|conectividad|lineas? celulares?)\b"),
    _rule("licencias y software como servicio", "1.04.05", MEDIUM,
          r"\b(renovacion\w* de licencia\w*|suscripcion\w* de software|licenciamiento "
          r"anual|software como servicio|saas)\b"),
    _rule("demarcacion y senalizacion vial", "1.08.02", MEDIUM,
          r"\b(demarcacion\w*|senalizacion vial)\b"),
    _rule("publicaciones", "1.03.01", LOW, r"\bpublicacion\w*\b"),
]

ENGINEERING_RULE = next(rule for rule in SERVICE_RULES if rule.name == "ingenieria y arquitectura")

GOODS_RULES = [
    _rule("combustibles", "2.01.01", HIGH,
          r"\b(combustible\w*|gasolina|diesel|lubricante\w*|aceite\w* (para|de) motor|grasa\w*|"
          r"gas lp|gas licuado|lpg)\b"),
    _rule("productos farmaceuticos", "2.01.02", HIGH,
          r"\b(medicament\w*|farmac\w*|vacuna\w*|medicina\w*)\b"),
    _rule("productos veterinarios", "2.01.03", HIGH,
          r"\b(veterinari\w* (producto|medicament|insumo)\w*|insumos? veterinari\w*)\b"),
    _rule("alimentos para animales", "2.02.04", HIGH,
          r"\b(alimento\w* (para|de) (animal\w*|perro\w*|gato\w*|caballo\w*|ganado|equin\w*|"
          r"canin\w*)|concentrado\w* para)\b"),
    _rule("alimentos y bebidas", "2.02.03", HIGH,
          r"\b(alimentos?|viveres|bebidas?|agua embotellada|cafe|azucar|lacteos?|comida\w*|"
          r"carne\w*|verduras?|abarrotes)\b"),
    _rule("productos agroforestales", "2.02.02", HIGH,
          r"\b(semilla\w*|plantula\w*|plantas? ornamental\w*|arboles?|vivero\w*|abono\w* "
          r"organico\w*|forestal\w*|material vegetal|grama|sustrato\w*|compost\w*|plantas)\b"),
    _rule("pinturas y diluyentes", "2.01.04", HIGH,
          r"\b(pintura\w*|diluyente\w*|thinner|barniz\w*|esmalte\w*|tinte\w*|solvente\w*)\b"),
    _rule("productos quimicos", "2.01.99", MEDIUM,
          r"\b(quimico\w*|reactivo\w*|fertilizante\w*|herbicida\w*|insecticida\w*|"
          r"pesticida\w*|fungicida\w*|abono\w*|gas refrigerante|acetileno|oxigeno|resina\w*|"
          r"aditivo\w*)\b"),
    _rule("repuestos y accesorios", "2.04.02", HIGH,
          r"\b(repuesto\w*|accesorios?|llanta\w*|neumatico\w*|filtro\w*|pastillas?|"
          r"amortiguador\w*|bujia\w*|piezas?|baterias? (para|de) (vehiculo|moto|camion|activos?)\w*)\b"),
    _rule("herramientas e instrumentos", "2.04.01", HIGH,
          r"\b(herramienta\w*|instrumento\w*|equipo\w* menor\w*|taladro\w*|machete\w*|"
          r"carretillo\w*|carretilla\w*|escalera\w*|pala|palas|pico|picos|martillo\w*|llaves? (inglesa|"
          r"mixta|de))\b"),
    _rule("equipo diverso (drones)", "5.01.99", MEDIUM,
          r"\b(dron|drones|vehiculo\w* aereo\w*)\b"),
    _rule("vehiculos", "5.01.02", HIGH,
          r"\b(vehiculo\w* (nuevo\w*|tipo|liviano\w*|pesado\w*|automotor\w*|automovil\w*)|"
          r"camion\w*|vagoneta\w*|pick ?up|motocicleta\w*|moto|cuadraciclo\w*|bicicleta\w*|"
          r"ambulancia\w*|patrulla\w*|bus|microbus|remolque\w*|trailer|montacarga\w*|"
          r"recolector\w*|automovil\w*|automotor\w*|furgon|cuatrimoto\w*|tractocamion|"
          r"vehiculos?|carreta\w*)\b"),
    _rule("maquinaria y equipo de produccion", "5.01.01", HIGH,
          r"\b(maquinaria|retroexcavadora\w*|excavadora\w*|tractor\w*|compactadora\w*|"
          r"cargador\w*|motoniveladora\w*|planta\w* electrica\w*|generador\w*|desbrozadora\w*|"
          r"soldadora\w*|compresor\w*|motobomba\w*|cortadora\w*|trituradora\w*|"
          r"hidrolavadora\w*|barredora\w*|chipeadora\w*|astilladora\w*|mezcladora\w*|"
          r"equipo\w* pesado\w*|rodillo\w*|niveladora\w*|zanjadora\w*|hidrovaciador\w*|"
          r"podadora\w*|sopladora\w*|motosierra\w*|bomba\w*)\b"),
    _rule("equipo de computo", "5.01.05", HIGH,
          r"\b(computador\w*|computadora\w*|laptop\w*|portatil\w*|notebook\w*|tablet\w*|"
          r"servidor\w*|impresora\w*|escaner|scanner|monitor\w*|ups|switch\w*|router\w*|"
          r"firewall|access point|punto\w* de acceso|nas|almacenamiento|equipo\w* de "
          r"computo|equipo\w* (informatico|tecnologico)\w*|workstation\w*|plotter\w*|"
          r"licencia\w*|software|hardware|rack\w*|storage|ipad\w*|macbook\w*|imac|"
          r"programa\w* de computo|sistema\w* de (informacion|gestion))\b"),
    _rule("equipo de comunicacion", "5.01.03", MEDIUM,
          r"\b(radio\w*|telefon\w*|celular\w*|antena\w*|repetidor\w*|central\w* telefonica\w*|"
          r"equipo\w* de comunicacion|megafono\w*|altavoz|altavoces|sistema\w* de sonido|"
          r"equipo\w* de sonido|sonido|"
          r"parlante\w*|microfono\w*|equipo\w* de audio|amplificador\w*|intercom\w*|"
          r"camara\w*|cctv|videovigilancia|televisor\w*|pantalla\w*|proyector\w*|"
          r"audiovisual\w*|videoconferencia)\b"),
    _rule("equipo sanitario y de laboratorio", "5.01.06", MEDIUM,
          r"\b(laboratorio|equipo\w* medico\w*|desfibrilador\w*|camilla\w*|autoclave\w*|"
          r"microscopio\w*|balanza\w*|sonometro\w*|estacion\w* meteorologica\w*|gps|"
          r"equipo\w* de medicion|estacion total|teodolito\w*|anemometro\w*|ultrasonido|"
          r"silla\w* de ruedas)\b"),
    _rule("equipo educacional y deportivo", "5.01.07", MEDIUM,
          r"\b(deportiv\w*|recreativ\w*|juegos infantiles|gimnasio\w*|equipo\w* de gimnasio|"
          r"maquinas? de ejercicio|pupitre\w*|instrumentos? musicales?|material didactico|"
          r"equipo\w* didactico\w*|balon\w*|pelota\w*|recreacion|playground\w*|"
          r"juegos? (para parques?|inclusiv\w*)|biosaludable\w*)\b"),
    _rule("mobiliario y equipo de oficina", "5.01.04", MEDIUM,
          r"\b(mobiliario|escritorio\w*|silla\w*|archivador\w*|archivos? (movil\w*|rodante\w*|"
          r"metalico\w*)|estante\w*|estanteria\w*|"
          r"librero\w*|casillero\w*|locker\w*|mesa\w*|pizarra\w*|armario\w*|gabinete\w*|"
          r"archivador\w*|modular\w*|mostrador\w*|sillon\w*|fotocopiadora\w*|trituradora de "
          r"papel|aire\w* acondicionado\w*|abanico\w*|persiana\w*|refrigeradora\w*|"
          r"microondas|cafetera\w*|dispensador\w*|ventilador\w*|caja\w* fuerte\w*|"
          r"mueble\w*|equipo\w* de oficina)\b"),
    _rule("terrenos", "5.03.01", MEDIUM,
          r"\b(terreno\w*|lote\w*|finca\w*|expropiacion\w*|servidumbre\w*|"
          r"adquisicion de (inmueble|propiedad)\w*|bien\w* inmueble\w*)\b"),
    _rule("materiales metalicos", "2.03.01", MEDIUM,
          r"\b(metalic\w*|acero|hierro|varilla\w*|lamina\w*|perfil\w*|tubo\w*|"
          r"estructura\w* metalica\w*|zinc|aluminio|alambre\w*|clavos?|tornillo\w*|"
          r"angular\w*|platina\w*|galvanizad\w*|rejilla\w*|verja\w*|reja\w*|tapa\w* de "
          r"tragante)\b"),
    _rule("materiales minerales y asfalticos", "2.03.02", HIGH,
          r"\b(cemento|concreto|arena|piedra|lastre|base granular|sub ?base|asfalto|mezcla "
          r"asfaltica|emulsion|bloques?|ladrillo\w*|agregados?|material\w* granular\w*|"
          r"premezclado|adoquin\w*|baldosa\w*|prefabricado\w*|losa\w*|mortero|grava|"
          r"piedrin|cantera)\b"),
    _rule("madera y derivados", "2.03.03", HIGH,
          r"\b(madera\w*|tablas?|tablilla\w*|plywood|polin\w*|formaleta\w*|osb)\b"),
    _rule("materiales electricos", "2.03.04", HIGH,
          r"\b(material\w* electric\w*|cable\w*|luminaria\w*|bombillo\w*|lampara\w*|led|"
          r"breaker\w*|interruptor\w*|toma ?corriente\w*|transformador\w*|conduit|reflector\w*|"
          r"panel\w* solar\w*|fusible\w*|tablero\w* electrico\w*|utp|conector\w*|poste\w*)\b"),
    _rule("materiales de vidrio", "2.03.05", HIGH, r"\b(vidrio\w*|espejo\w*|cristal\w*)\b"),
    _rule("materiales de plastico", "2.03.06", MEDIUM,
          r"\b(plastic\w*|pvc|polietileno|manguera\w*|geomembrana\w*)\b"),
    _rule("materiales de construccion", "2.03.99", MEDIUM,
          r"\b(material\w* (de|para) (la |el )?(construccion|mantenimiento|obra|ferreteria)\w*|"
          r"ferreteria|impermeabilizante\w*|sellador\w*|ceramica\w*|azulejo\w*|puerta\w*|"
          r"ventana\w*|sanitario\w*|inodoro\w*|lavamanos|grifo\w*|fontaneria|plomeria|"
          r"insumos? de construccion)\b"),
    _rule("utiles medicos", "2.99.02", HIGH,
          r"\b(insumos? medic\w*|material\w* medic\w*|hospitalari\w*|guantes? (quirurgico|de "
          r"latex|de nitrilo)\w*|mascarilla\w*|alcohol en gel|jeringa\w*|curacion|botiquin\w*|"
          r"bloqueador\w*|repelente\w*)\b"),
    _rule("utiles de resguardo y seguridad", "2.99.06", HIGH,
          r"\b(proteccion personal|epp|casco\w*|lentes de seguridad|chaleco\w* reflect\w*|"
          r"botas? de seguridad|extintor\w*|equipo\w* de seguridad|conos?|cinta\w* de "
          r"seguridad|candado\w*|municion\w*|esposas|baston\w*|gas pimienta|chaleco\w* "
          r"antibala\w*|escudo\w*|equipo\w* policial\w*|linterna\w*|resguardo y seguridad|"
          r"materiales? de seguridad)\b"),
    _rule("utiles de limpieza", "2.99.05", HIGH,
          r"\b(limpieza|desinfectante\w*|detergente\w*|jabon\w*|cloro|escoba\w*|trapeador\w*|"
          r"papel higienico|bolsas? (plasticas|para basura|de basura)|insumos? de limpieza|"
          r"aseo|suavizante\w*|desengrasante\w*|cepillo\w*)\b"),
    _rule("textiles y vestuario", "2.99.04", HIGH,
          r"\b(uniforme\w*|vestuario|camisa\w*|camiseta\w*|pantalon\w*|zapato\w*|botas?|"
          r"chaleco\w*|gorra\w*|sombrero\w*|impermeable\w*|textil\w*|tela\w*|mantel\w*|"
          r"toalla\w*|sabana\w*|calzado\w*|overol\w*|delantal\w*|bandera\w*|ropa|"
          r"confeccion de|jacket\w*|traje\w*|capas?|poncho\w*)\b"),
    _rule("utiles de cocina y comedor", "2.99.07", MEDIUM,
          r"\b(vajilla\w*|platos|vasos|cubiertos|ollas?|utensilios|desechables|termos?|"
          r"menaje)\b"),
    _rule("productos de papel e impresos", "2.99.03", MEDIUM,
          r"\b(afiches?|brochure\w*|volantes?|banner\w*|formularios?|libros?|revistas?|"
          r"calcomania\w*|boletas?|carnet\w*|bolsas? de papel|cajas? de carton|"
          r"papel (de seguridad|membretado)|carton)\b"),
    _rule("utiles de oficina y computo", "2.99.01", HIGH,
          r"\b(papel|utiles de oficina|material\w* de oficina|toner|tonner|tinta\w*|"
          r"cartucho\w*|boligrafo\w*|folder\w*|lapicero\w*|cuaderno\w*|grapad\w*|"
          r"etiqueta\w*|marcador\w*|calculadora\w*|memoria usb|mouse|teclado\w*|"
          r"cable\w* hdmi|disco\w* duro\w*|insumos? de computo|cinta\w*|suministros? de "
          r"oficina)\b"),
    _rule("senalizacion", "2.99.99", LOW,
          r"\b(senal\w*|senalizacion|rotulo\w*|letrero\w*)\b"),
    _rule("materiales y suministros varios", "2.99.99", LOW,
          r"\b(materiales|suministros|articulos|insumos|compras? varias?)\b"),
]

CATEGORY_FALLBACK = {
    "Infraestructura y Construcción": "5.02.99",
    "Tecnología e Informática": "5.01.05",
    "Seguridad y Vigilancia": "1.04.06",
    "Servicios Profesionales": "1.04.04",
    "Mantenimiento y Reparación": "1.08.99",
    "Materiales y Suministros": "2.99.99",
    "Salud y Bienestar Social": "1.04.01",
    "Capacitación y Eventos": "1.07.01",
    "Comunicación y Publicidad": "1.03.02",
    "Alquiler de Maquinaria y Equipos": "1.01.02",
    "Alimentación": "1.07.02",
    "Medio Ambiente y Residuos": "1.04.06",
}


def _best_match(rules: list[Rule], text: str) -> Rule | None:
    """Pick the rule whose object appears first in the description.

    In Spanish the head noun usually comes first ("compra de madera para áreas
    recreativas"), so the earliest match is the most reliable. Low-confidence
    rules are only a fallback so that generic words ("materiales") never beat a
    specific object that appears later.
    """
    for tier in (
        [rule for rule in rules if rule.confidence != LOW],
        [rule for rule in rules if rule.confidence == LOW],
    ):
        candidates = [
            (match.start(), index, rule)
            for index, rule in enumerate(tier)
            if (match := rule.pattern.search(text))
        ]
        if candidates:
            return min(candidates, key=lambda item: (item[0], item[1]))[2]
    return None


def _main_action(text: str) -> tuple[str | None, int]:
    positions = {
        action: match.start()
        for action, pattern in ACTION_PATTERNS.items()
        if (match := pattern.search(text))
    }
    if not positions:
        return None, -1
    action = min(positions, key=positions.get)
    return action, positions[action]


FLEET_WORK_ORDER = re.compile(r"\bactivos?\b.*\b(ot|orden de trabajo)\b|\bot\b \d+")
DESIGN_AND_BUILD = re.compile(r"\bdiseno\w* (y|e)? ?(construccion|ejecucion|obra)\w*")


def classify_description(
    description: object, category: object = None
) -> Classification:
    """Return the most likely CGR expense sub-account for a procedure description."""
    text = normalize_text(description)
    if text:
        action, action_start = _main_action(text)

        if action in ("build", "maintenance") and FLEET_WORK_ORDER.search(text):
            action = "maintenance"

        if action == "rental":
            rule = _best_match(RENTAL_RULES, text) or RENTAL_DEFAULT
            return Classification(rule.code, rule.confidence, rule.name)

        if action in ("build", "maintenance"):
            professional = ENGINEERING_RULE.pattern.search(text)
            if (
                professional
                and professional.start() <= action_start
                and not DESIGN_AND_BUILD.search(text)
            ):
                return Classification(
                    ENGINEERING_RULE.code, ENGINEERING_RULE.confidence, ENGINEERING_RULE.name
                )

        if action == "maintenance":
            rule = _best_match(MAINTENANCE_RULES, text) or MAINTENANCE_DEFAULT
            return Classification(rule.code, rule.confidence, rule.name)

        if action == "build":
            rule = _best_match(BUILD_RULES, text)
            if rule is None:
                rule = _best_match(SERVICE_RULES + GOODS_RULES, text) or BUILD_DEFAULT
            return Classification(rule.code, rule.confidence, rule.name)

        ordered = (
            GOODS_RULES + SERVICE_RULES
            if action == "purchase"
            else SERVICE_RULES + GOODS_RULES
        )
        rule = _best_match(ordered, text)
        if rule is not None:
            return Classification(rule.code, rule.confidence, rule.name)

    fallback = CATEGORY_FALLBACK.get(category) if isinstance(category, str) else None
    if fallback:
        return Classification(fallback, LOW, f"categoría: {category}")
    return Classification(None, UNCLASSIFIED, "sin coincidencia")


OTHER_CATEGORIES = ("Otros", "Sin categoría")

# Product category assigned to procedures that the keyword categories left in "Otros".
# Longest matching code prefix wins, so a full sub-account code overrides its account.
CATEGORY_BY_SUBACCOUNT = {
    "0": "Remuneraciones",
    "1.01": "Alquiler de Maquinaria y Equipos",
    "1.01.01": "Alquiler de Edificios y Locales",
    "1.02": "Servicios Básicos y Telecomunicaciones",
    "1.03": "Comunicación y Publicidad",
    "1.03.04": "Vehículos y Transporte",
    "1.03.06": "Servicios Financieros y Digitales",
    "1.03.07": "Servicios Financieros y Digitales",
    "1.04": "Servicios Profesionales",
    "1.04.01": "Salud y Bienestar Social",
    "1.04.05": "Tecnología e Informática",
    "1.04.06": "Servicios Generales",
    "1.05": "Viajes y Transporte de Personas",
    "1.06": "Seguros",
    "1.07": "Capacitación y Eventos",
    "1.08": "Mantenimiento y Reparación",
    "1.09": "Impuestos y Derechos",
    "1.99": "Servicios Diversos",
    "2.01": "Productos Químicos y Combustibles",
    "2.01.02": "Salud y Bienestar Social",
    "2.01.03": "Salud y Bienestar Social",
    "2.02": "Alimentación",
    "2.02.02": "Medio Ambiente y Residuos",
    "2.03": "Materiales de Construcción",
    "2.04": "Herramientas y Repuestos",
    "2.99": "Materiales y Suministros",
    "2.99.01": "Útiles y Materiales de Oficina",
    "2.99.02": "Salud y Bienestar Social",
    "2.99.03": "Útiles y Materiales de Oficina",
    "2.99.04": "Vestuario y Textiles",
    "2.99.05": "Útiles de Limpieza",
    "2.99.06": "Seguridad y Vigilancia",
    "5.01": "Maquinaria y Equipo",
    "5.01.02": "Vehículos y Transporte",
    "5.01.03": "Tecnología e Informática",
    "5.01.04": "Mobiliario y Equipo de Oficina",
    "5.01.05": "Tecnología e Informática",
    "5.01.06": "Salud y Bienestar Social",
    "5.01.07": "Deporte y Recreación",
    "5.02": "Infraestructura y Construcción",
    "5.03": "Terrenos e Inmuebles",
    "5.99": "Bienes Duraderos Diversos",
}


def category_from_subaccount(code: object) -> str | None:
    """Return the product category associated with a CGR sub-account code."""
    if not isinstance(code, str) or not code:
        return None
    parts = code.split(".")
    for size in range(len(parts), 0, -1):
        category = CATEGORY_BY_SUBACCOUNT.get(".".join(parts[:size]))
        if category:
            return category
    return None


def reassign_other_categories(
    frame: pd.DataFrame,
    category_column: str = "categoría",
    code_column: str = "subcuenta_cgr",
) -> pd.DataFrame:
    """Replace "Otros"/"Sin categoría" with the category implied by the CGR sub-account."""
    output = frame.copy()
    is_other = output[category_column].isna() | output[category_column].isin(OTHER_CATEGORIES)
    derived = output[code_column].map(category_from_subaccount)
    replace = is_other & derived.notna()
    output[f"{category_column}_origen"] = np.where(replace, "Subcuenta CGR", "Palabras clave")
    output.loc[replace, category_column] = derived[replace]
    return output


def load_account_catalog(detail_path: Path) -> dict[str, str]:
    """Return {account code: description} for CGR expense accounts."""
    detail = pd.read_parquet(
        detail_path, columns=["flow", "account_code", "account_description"]
    )
    expenses = detail[detail["flow"].eq("EGRESO")]
    return (
        expenses.groupby("account_code")["account_description"]
        .agg(lambda values: values.mode().iat[0].split("//")[0].strip())
        .to_dict()
    )


def classify_procedures(
    frame: pd.DataFrame,
    description_column: str = "descripción",
    category_column: str | None = "categoría",
    catalog: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Add CGR sub-account columns to a procedures dataframe."""
    categories = (
        frame[category_column]
        if category_column and category_column in frame.columns
        else pd.Series(None, index=frame.index)
    )
    results = [
        classify_description(description, category)
        for description, category in zip(frame[description_column], categories)
    ]
    catalog = catalog or {}
    output = frame.copy()
    output["subcuenta_cgr"] = [result.code for result in results]
    output["subcuenta_cgr_descripcion"] = [
        catalog.get(result.code, "") if result.code else "Sin clasificar"
        for result in results
    ]
    output["subcuenta_cgr_confianza"] = [result.confidence for result in results]
    output["subcuenta_cgr_regla"] = [result.rule for result in results]
    return output
