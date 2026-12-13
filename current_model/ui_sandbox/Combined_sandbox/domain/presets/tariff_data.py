"""
Utility tariff preset catalogs (DSO, Energy Supplier, Metering) and legacy key aliases.
"""

from typing import Any, Dict

UTILITY_DSO_PRESETS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "Enexis Netbeheer B.V.": {
        "MV-D (125 to 1,500 kW)": {
            "capacity_fee_kw_mo": 2.44,
            "peak_fee_kw_mo": 3.71,
            "connection_fee_mo": round(1653.0 / 12.0, 2),
            "fixed_fee_mo": round(441.0 / 12.0, 2),
            "transport_eur_kwh": 0.025,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "MV/LV (> 50 to 125 kW)": {
            "capacity_fee_kw_mo": 4.20,
            "peak_fee_kw_mo": 3.71,
            "connection_fee_mo": round(381.0 / 12.0, 2),
            "fixed_fee_mo": round(441.0 / 12.0, 2),
            "transport_eur_kwh": 0.025,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "LV (up to 50 kW)": {
            "capacity_fee_kw_mo": 1.34,
            "peak_fee_kw_mo": 0.00,
            "connection_fee_mo": round(381.0 / 12.0, 2),
            "fixed_fee_mo": round(18.0 / 12.0, 2),
            "transport_eur_kwh": 0.061,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "MV-T (> 1,500 kW)": {
            "capacity_fee_kw_mo": 2.31,
            "peak_fee_kw_mo": 3.10,
            "connection_fee_mo": round(1653.0 / 12.0, 2),
            "fixed_fee_mo": round(441.0 / 12.0, 2),
            "transport_eur_kwh": 0.015,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
    },
    "Liander Netbeheer B.V.": {
        "MV-D (125 to 1,500 kW)": {
            "capacity_fee_kw_mo": 2.50,
            "peak_fee_kw_mo": 3.65,
            "connection_fee_mo": round(1620.0 / 12.0, 2),
            "fixed_fee_mo": round(430.0 / 12.0, 2),
            "transport_eur_kwh": 0.024,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "MV/LV (> 50 to 125 kW)": {
            "capacity_fee_kw_mo": 4.15,
            "peak_fee_kw_mo": 3.65,
            "connection_fee_mo": round(375.0 / 12.0, 2),
            "fixed_fee_mo": round(430.0 / 12.0, 2),
            "transport_eur_kwh": 0.024,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "LV (up to 50 kW)": {
            "capacity_fee_kw_mo": 1.40,
            "peak_fee_kw_mo": 0.00,
            "connection_fee_mo": round(375.0 / 12.0, 2),
            "fixed_fee_mo": round(18.0 / 12.0, 2),
            "transport_eur_kwh": 0.058,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "MV-T (> 1,500 kW)": {
            "capacity_fee_kw_mo": 2.25,
            "peak_fee_kw_mo": 3.05,
            "connection_fee_mo": round(1620.0 / 12.0, 2),
            "fixed_fee_mo": round(430.0 / 12.0, 2),
            "transport_eur_kwh": 0.014,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
    },
    "Stedin Netbeheer B.V.": {
        "MV (125 to 1,500 kW)": {
            "capacity_fee_kw_mo": 2.40,
            "peak_fee_kw_mo": 3.80,
            "connection_fee_mo": round(1590.0 / 12.0, 2),
            "fixed_fee_mo": round(450.0 / 12.0, 2),
            "transport_eur_kwh": 0.026,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "Transformer MV/LV (> 50 to 125 kW)": {
            "capacity_fee_kw_mo": 4.25,
            "peak_fee_kw_mo": 3.80,
            "connection_fee_mo": round(390.0 / 12.0, 2),
            "fixed_fee_mo": round(450.0 / 12.0, 2),
            "transport_eur_kwh": 0.026,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "LV (up to 50 kW)": {
            "capacity_fee_kw_mo": 1.55,
            "peak_fee_kw_mo": 0.00,
            "connection_fee_mo": round(74.44 / 12.0, 2),
            "fixed_fee_mo": round(18.0 / 12.0, 2),
            "transport_eur_kwh": 0.060,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
        "Transformer HV+TS/MV (> 1,500 kW)": {
            "capacity_fee_kw_mo": 3.79,
            "peak_fee_kw_mo": 5.30,
            "connection_fee_mo": round(3642.0 / 12.0, 2),
            "fixed_fee_mo": round(2760.0 / 12.0, 2),
            "transport_eur_kwh": 0.012,
            "penalty_kw": 15.00,
            "adjust_capacity_on_breach": True,
            "tax_credit_yr": 635.0,
        },
    },
    "EDEMSA Mendoza (Single-Utility)": {
        "T2 RMT (Bodegas Salentein 430 kW)": {
            "currency_code": "ARS",
            "market_mode": "single_utility",
            "enable_pillar_1_supplier": False,
            "enable_pillar_2_dso": True,
            "enable_pillar_3_metering": False,
            "enable_pillar_4_taxes": True,
            "capacity_fee_kw_mo": 40607.0460,
            "peak_fee_kw_mo": 8554.4390,
            "connection_fee_mo": 0.0,
            "fixed_fee_mo": 514145.55,
            "transport_eur_kwh": 66.773700,
            "enable_three_window_tou": True,
            "transport_peak_kwh": 68.433566,
            "transport_offpeak_kwh": 66.101706,
            "transport_shoulder_kwh": 66.773700,
            "penalty_kw": 40607.0460,
            "enable_excess_capacity_penalty": True,
            "adjust_capacity_on_breach": False,
            "bill_peak_demand_on_peak_tou_only": True,
            "regulatory_adjustments_monthly": 7848661.60,
            "energy_tax_kwh": 0.0,
            "tax_surcharge_pct": 12.51602578,
            "tax_credit_yr": 0.0,
            "vat_rate_pct": 27.0,
            "vat_applies_to_levies": False,
        },
    },
}

UTILITY_SUPPLIER_PRESETS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "Vattenfall Business": {
        "Fixed 1-Year (Dual TOU HT/NT)": {
            "energy_price_eur_kwh": 0.125,
            "pricing_mode": "dual_tou",
            "peak_ht_eur_kwh": 0.134,
            "offpeak_nt_eur_kwh": 0.116,
            "gvo_surcharge_eur_kwh": 0.003,
            "fixed_fee_mo": round(180.0 / 12.0, 2),
        },
        "Fixed 3-Year (Standard Single Rate)": {
            "energy_price_eur_kwh": 0.121,
            "pricing_mode": "single",
            "peak_ht_eur_kwh": 0.129,
            "offpeak_nt_eur_kwh": 0.113,
            "gvo_surcharge_eur_kwh": 0.002,
            "fixed_fee_mo": round(195.0 / 12.0, 2),
        },
        "Dynamic EPEX Spot Business": {
            "energy_price_eur_kwh": 0.120,
            "pricing_mode": "dual_tou",
            "peak_ht_eur_kwh": 0.128,
            "offpeak_nt_eur_kwh": 0.110,
            "gvo_surcharge_eur_kwh": 0.004,
            "fixed_fee_mo": round(180.0 / 12.0, 2),
        },
    },
    "Eneco Business": {
        "Fixed 1-Year (Dual TOU HT/NT)": {
            "energy_price_eur_kwh": 0.127,
            "pricing_mode": "dual_tou",
            "peak_ht_eur_kwh": 0.136,
            "offpeak_nt_eur_kwh": 0.118,
            "gvo_surcharge_eur_kwh": 0.003,
            "fixed_fee_mo": round(160.0 / 12.0, 2),
        },
        "Fixed 3-Year (Standard Single Rate)": {
            "energy_price_eur_kwh": 0.122,
            "pricing_mode": "single",
            "peak_ht_eur_kwh": 0.130,
            "offpeak_nt_eur_kwh": 0.114,
            "gvo_surcharge_eur_kwh": 0.002,
            "fixed_fee_mo": round(175.0 / 12.0, 2),
        },
    },
    "Essent Business": {
        "Fixed 1-Year (Dual TOU HT/NT)": {
            "energy_price_eur_kwh": 0.123,
            "pricing_mode": "dual_tou",
            "peak_ht_eur_kwh": 0.132,
            "offpeak_nt_eur_kwh": 0.114,
            "gvo_surcharge_eur_kwh": 0.003,
            "fixed_fee_mo": round(190.0 / 12.0, 2),
        },
        "Fixed 3-Year (Standard Single Rate)": {
            "energy_price_eur_kwh": 0.120,
            "pricing_mode": "single",
            "peak_ht_eur_kwh": 0.128,
            "offpeak_nt_eur_kwh": 0.112,
            "gvo_surcharge_eur_kwh": 0.002,
            "fixed_fee_mo": round(205.0 / 12.0, 2),
        },
    },
    "Shell Energy": {
        "Direct Fixed 1-Year": {
            "energy_price_eur_kwh": 0.126,
            "pricing_mode": "single",
            "peak_ht_eur_kwh": 0.133,
            "offpeak_nt_eur_kwh": 0.119,
            "gvo_surcharge_eur_kwh": 0.002,
            "fixed_fee_mo": round(200.0 / 12.0, 2),
        },
    },
}

UTILITY_METERING_PRESETS: Dict[str, Dict[str, Dict[str, float]]] = {
    "Fudura B.V.": {
        "15-Min Interval Telemetry MV (Large Consumer)": {
            "fixed_fee_mo": round(900.0 / 12.0, 2),
        },
        "Instrument Transformers MV (CT/VT)": {
            "fixed_fee_mo": round(1550.0 / 12.0, 2),
        },
        "Small Consumer / Sub-Metering": {
            "fixed_fee_mo": round(420.0 / 12.0, 2),
        },
    },
    "Joulz Metering": {
        "Large Consumer Telemetry MV": {
            "fixed_fee_mo": round(850.0 / 12.0, 2),
        },
        "Instrument Transformers MV": {
            "fixed_fee_mo": round(1480.0 / 12.0, 2),
        },
    },
    "Kenter B.V.": {
        "Large Consumer 15-Min Telemetry": {
            "fixed_fee_mo": round(880.0 / 12.0, 2),
        },
        "Telemetry + Transformers Bundle": {
            "fixed_fee_mo": round(2350.0 / 12.0, 2),
        },
    },
}

_PRESET_KEY_ALIASES: Dict[str, str] = {
    "MS-D (125 t/m 1.500 kW)": "MV-D (125 to 1,500 kW)",
    "MS/LS (> 50 t/m 125 kW)": "MV/LV (> 50 to 125 kW)",
    "LS (t/m 50 kW)": "LV (up to 50 kW)",
    "MS-T (> 1.500 kW)": "MV-T (> 1,500 kW)",
    "MS (125 t/m 1.500 kW)": "MV (125 to 1,500 kW)",
    "Trafo MS/LS (> 50 t/m 125 kW)": "Transformer MV/LV (> 50 to 125 kW)",
    "Trafo HS+TS/MS (> 1.500 kW)": "Transformer HV+TS/MV (> 1,500 kW)",
    "Vattenfall Zakelijk": "Vattenfall Business",
    "Eneco Zakelijk": "Eneco Business",
    "Essent Zakelijk": "Essent Business",
    "Vast 1 Jaar (Dubbeltarief HT/NT)": "Fixed 1-Year (Dual TOU HT/NT)",
    "Vast 3 Jaar (Zekerheid)": "Fixed 3-Year (Standard Single Rate)",
    "Dynamisch EPEX Spot Zakelijk": "Dynamic EPEX Spot Business",
    "Kwartierdata Telemetrie MS (Grootverbruik RLM)": "15-Min Interval Telemetry MV (Large Consumer)",
    "Meettransformatoren MS (Trafo CT/VT)": "Instrument Transformers MV (CT/VT)",
    "Kleinverbruik / Tussenmeting": "Small Consumer / Sub-Metering",
    "Joulz Meetbedrijf": "Joulz Metering",
    "Grootverbruik Telemetrie MS": "Large Consumer Telemetry MV",
    "Meettransformatoren MS": "Instrument Transformers MV",
    "Grootverbruik Kwartierdata Telemetrie": "Large Consumer 15-Min Telemetry",
    "Combinatie Telemetrie + Transformatoren": "Telemetry + Transformers Bundle",
}

__all__ = [
    "UTILITY_DSO_PRESETS",
    "UTILITY_SUPPLIER_PRESETS",
    "UTILITY_METERING_PRESETS",
    "_PRESET_KEY_ALIASES",
]
