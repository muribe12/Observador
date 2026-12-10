import unittest

import pandas as pd

from cgr_account_classifier import (
    HIGH,
    LOW,
    UNCLASSIFIED,
    classify_description,
    classify_procedures,
    category_from_subaccount,
    normalize_text,
    reassign_other_categories,
)

# Real SICOP descriptions reviewed manually against the CGR object-of-expense catalog.
EXPECTED_ACCOUNTS = [
    ("Compra de gasolina regular para vehículos de Hacienda Municipal.", "2.01.01"),
    ("Reparación de la motocicleta SM 8018", "1.08.05"),
    ("ADQUISICIÓN DE MOTOCICLETAS", "5.01.02"),
    ("COMPRA DE REPUESTOS PARA EL ACTIVO N° 6035 SEGÚN OT N° 56162", "2.04.02"),
    ("COMPRA DE LLANTAS PARA LA FLOTILLA VEHICULAR DEL SERVICIO DE RECOLECCIÓN", "2.04.02"),
    ("Compra de madera para el Proceso de Embellecimiento de Areas Recreativas", "2.03.03"),
    ("Estudio de laboratorio de suelos en Cementerio San Juan de Dios", "1.04.03"),
    ("Estudio hidrológico y modelaje hidráulico para obras de Mitigación en calle 7", "1.04.03"),
    ("CONTRATACIÓN SERVICIOS PROFESIONALES DE INGENIERO ELÉCTRICO PARA DISEÑO DE CABLEADO", "1.04.03"),
    ("SERVICIOS DE MANO DE OBRA ESPECIALIZADA PARA EL MANTENIMIENTO PREVENTIVO DE VEHICULOS", "1.08.05"),
    ("SERVICIO DE RENOVACIÓN ANUAL SOPORTE ORACLE 2025", "1.08.08"),
    ("CONTRATACIÓN PUBLICACIONES EN DIARIO OFICIAL LA GACETA", "1.03.01"),
    ("Compra de Uniforme para Banda Municipal", "2.99.04"),
    ("ALQUILER DE PANTALLAS PARA FESTIVAL DE LA LUZ", "1.01.02"),
    ("Construcción de Centro de Desarrollo Humano Cantonal UVA", "5.02.01"),
    ("REMODELACION Y ACONDICIONAMIENTO DE PARQUES", "5.02.06"),
    ("Servicio de demarcacion vial horizontal y vertical", "1.08.02"),
    ("COMPRA DE CARRETILLA TIPO PERRA PARA USO DE OFICINA", "2.04.01"),
    ("Compra de bloqueadores", "2.99.02"),
    ("ADQUISICION DE BIEN INMUEBLE", "5.03.01"),
    ("Adquisición de sistema de almacenamiento conectado a la red NAS", "5.01.05"),
    ("CONTRATACION PARA COMPRA DE ARMARIO PARA ALMACENAMIENTO DE ARMAS DE FUEGO", "5.01.04"),
    ("CONTRATACIÓN PARA COMPRA DE VEHÍCULO AÉREO NO TRIPULADO (DRON)", "5.01.99"),
    ("Contratación para la construcción de obra civil y electromecánica para la "
     "iluminación de parques públicos", "5.02.07"),
    ("PPP Renovación del Parque Alma Máter, mediante la adquisición de Mobiliario", "5.02.06"),
    ("Servicio de mantenimiento correctivo para el activo 4025 ot 64479 según archivo adjunto", "1.08.05"),
]


class ClassifyDescriptionTests(unittest.TestCase):
    def test_reviewed_descriptions_map_to_expected_subaccount(self):
        for description, expected in EXPECTED_ACCOUNTS:
            with self.subTest(description=description):
                self.assertEqual(classify_description(description).code, expected)

    def test_specific_object_has_high_confidence(self):
        self.assertEqual(
            classify_description("Compra de gasolina regular para vehículos").confidence,
            HIGH,
        )

    def test_fleet_work_order_without_vehicle_is_low_confidence(self):
        result = classify_description("SERVICIO DE REPARACION DEL ACTIVO 40985 OT 69297")

        self.assertEqual(result.code, "1.08.05")
        self.assertEqual(result.confidence, LOW)

    def test_unknown_description_is_unclassified_without_category(self):
        result = classify_description("Contratación Fore Movimiento Afro")

        self.assertIsNone(result.code)
        self.assertEqual(result.confidence, UNCLASSIFIED)

    def test_category_is_used_as_low_confidence_fallback(self):
        result = classify_description("Contratación Fore Movimiento Afro", "Salud y Bienestar Social")

        self.assertEqual(result.code, "1.04.01")
        self.assertEqual(result.confidence, LOW)

    def test_empty_and_missing_descriptions_do_not_fail(self):
        for value in (None, float("nan"), "", "   "):
            self.assertEqual(classify_description(value).confidence, UNCLASSIFIED)

    def test_normalizes_accents_and_non_breaking_spaces(self):
        self.assertEqual(normalize_text("Compra\xa0de  ÑANDÚ, café"), "compra de nandu cafe")


class ReassignOtherCategoriesTests(unittest.TestCase):
    def test_other_category_is_replaced_by_subaccount_category(self):
        frame = pd.DataFrame({
            "categoría": ["Otros", "Sin categoría", None, "Tecnología e Informática", "Otros"],
            "subcuenta_cgr": ["2.99.04", "5.01.04", "1.04.99", "2.99.04", None],
        })

        result = reassign_other_categories(frame)

        self.assertEqual(
            result["categoría"].tolist(),
            [
                "Vestuario y Textiles",
                "Mobiliario y Equipo de Oficina",
                "Servicios Profesionales",
                "Tecnología e Informática",
                "Otros",
            ],
        )
        self.assertEqual(
            result["categoría_origen"].tolist(),
            ["Subcuenta CGR", "Subcuenta CGR", "Subcuenta CGR", "Palabras clave", "Palabras clave"],
        )
        self.assertEqual(frame["categoría"].iloc[0], "Otros")

    def test_full_code_overrides_account_prefix(self):
        self.assertEqual(category_from_subaccount("1.04.01"), "Salud y Bienestar Social")
        self.assertEqual(category_from_subaccount("1.04.99"), "Servicios Profesionales")
        self.assertIsNone(category_from_subaccount(None))
        self.assertIsNone(category_from_subaccount("9.02.01"))

    def test_every_classifier_code_maps_to_a_category(self):
        from cgr_account_classifier import (
            BUILD_DEFAULT, BUILD_RULES, GOODS_RULES, MAINTENANCE_DEFAULT,
            MAINTENANCE_RULES, RENTAL_DEFAULT, RENTAL_RULES, SERVICE_RULES,
        )
        rules = (
            RENTAL_RULES + [RENTAL_DEFAULT] + BUILD_RULES + [BUILD_DEFAULT]
            + MAINTENANCE_RULES + [MAINTENANCE_DEFAULT] + SERVICE_RULES + GOODS_RULES
        )
        unmapped = sorted({rule.code for rule in rules if category_from_subaccount(rule.code) is None})
        self.assertEqual(unmapped, [])


class ClassifyProceduresTests(unittest.TestCase):
    def test_adds_account_columns_with_catalog_descriptions(self):
        frame = pd.DataFrame({"descripción": ["Compra de gasolina", "texto sin sentido"]})
        catalog = {"2.01.01": "Combustibles y lubricantes"}

        result = classify_procedures(frame, category_column=None, catalog=catalog)

        self.assertEqual(result.loc[0, "subcuenta_cgr"], "2.01.01")
        self.assertTrue(pd.isna(result.loc[1, "subcuenta_cgr"]))
        self.assertEqual(
            result["subcuenta_cgr_descripcion"].tolist(),
            ["Combustibles y lubricantes", "Sin clasificar"],
        )
        self.assertEqual(result["subcuenta_cgr_confianza"].tolist(), [HIGH, UNCLASSIFIED])
        self.assertNotIn("subcuenta_cgr", frame.columns)


if __name__ == "__main__":
    unittest.main()
