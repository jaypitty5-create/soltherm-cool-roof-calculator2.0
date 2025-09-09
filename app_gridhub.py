
import math
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="SOLTHERM — Kalkulator Dachu Chłodnego", layout="wide")

# --- BRANDING ---
c1, c2 = st.columns([1, 3])
with c1:
    st.image("soltherm.png", caption="SOLTHERM", use_column_width=True)
with c2:
    st.title("Kalkulator Dachu Chłodnego (PL) — wersja GridHub/GitHub")
    st.caption("Zwiększona skala wykresów ('diapazon') + te same założenia i UI.")

# ---------- PARAMS ----------
TSR = 0.88
EMISSIVITY = 0.904
SRI = 111

st.caption(f"Parametry powłoki: TSR = {TSR*100:.0f}%, emisyjność = {EMISSIVITY:.3f}, SRI = {SRI}")

with st.expander("O aplikacji"):
    st.markdown(
        """
        Ten kalkulator pokazuje roczne i 20-letnie oszczędności energii elektrycznej, kosztów i emisji CO₂
        dzięki zastosowaniu chłodnego dachu (TSR 88%, emisyjność 0.904, SRI 111) w porównaniu do ciemnego dachu.

        Zależność bazowa: **5833 Btu/ft²/rok** oszczędności chłodu dla parametrów powłoki powyżej.
        Wynik jest skalowany przez: powierzchnię dachu, efektywność klimatyzacji (EER),
        oraz izolacyjność dachu i ścian.
        """
    )

# ---------- SIDEBAR ----------
st.sidebar.header("Wejścia")
default_price = 0.85   # PLN/kWh
default_ef = 0.77      # kg CO2/kWh

area_m2 = st.sidebar.number_input("Powierzchnia dachu (m²)", min_value=10.0, value=1000.0, step=10.0)
roof_type = st.sidebar.selectbox("Rodzaj dachu", ["Blacha (metal)", "Beton", "Papa/bitum"], index=0)

st.sidebar.subheader("Izolacja")
roof_ins_choice = st.sidebar.selectbox("Izolacja dachu (mm)", ["Brak", "XPS-50", "XPS-80", "XPS-100", "XPS-150"], index=0)
wall_ins_choice = st.sidebar.selectbox("Izolacja ścian (mm)", ["Brak", "XPS-50"], index=0)

ac_band = st.sidebar.selectbox("Efektywność klimatyzacji (przedział)",
                               ["Stary", "Standard", "Wysoka sprawność"], index=1)
custom_eer_on = st.sidebar.checkbox("Podaj własny EER", value=False)
if custom_eer_on:
    eer = st.sidebar.number_input("EER (Energy Efficiency Ratio)", min_value=5.0, value=11.0, step=0.5)
else:
    eer = 9.0 if ac_band == "Stary" else (11.0 if ac_band == "Standard" else 13.0)

price_pln = st.sidebar.number_input("Cena energii (zł/kWh)", min_value=0.0, value=default_price, step=0.05)
ef_kg_per_kwh = st.sidebar.number_input("Współczynnik emisji CO₂ (kg/kWh)", min_value=0.0, value=default_ef, step=0.01)

st.sidebar.markdown("---")
st.sidebar.subheader("Ustawienia wykresów (diapazon)")
auto_scale = st.sidebar.checkbox("Auto-dopasowanie zakresów", value=True)
cum_max_override = st.sidebar.number_input("Maks. oś Y (kumulacja 20 lat)", min_value=0.0, value=150000.0, step=5000.0)
trees_max_override = st.sidebar.number_input("Maks. drzewa (szt./rok)", min_value=0.0, value=300.0, step=10.0)
km_max_override = st.sidebar.number_input("Maks. km (km/rok)", min_value=0.0, value=40000.0, step=1000.0)

# ---------- CALC MODEL ----------
roof_multipliers = {"Blacha (metal)": 1.00, "Beton": 0.95, "Papa/bitum": 1.05}
roof_mult = roof_multipliers[roof_type]

XPS_LAMBDA = 0.034  # W/mK
def thickness_from_choice(choice: str) -> float:
    if choice.startswith("XPS-"):
        mm = float(choice.split("-")[1])
        return mm / 1000.0
    return 0.0

t_roof = thickness_from_choice(roof_ins_choice)
t_wall = thickness_from_choice(wall_ins_choice)

R_roof_xps = (t_roof / XPS_LAMBDA) if t_roof > 0 else 0.0
R_wall_xps = (t_wall / XPS_LAMBDA) if t_wall > 0 else 0.0

R_base_roof = {"Blacha (metal)": 0.17, "Beton": 0.50, "Papa/bitum": 0.25}[roof_type]
R_si, R_se = 0.10, 0.04

R_total_roof = R_si + R_base_roof + R_roof_xps + R_se
U_roof = 1.0 / R_total_roof
R_base_wall = 0.45
R_total_wall = R_si + R_base_wall + R_wall_xps + R_se
U_wall = 1.0 / R_total_wall

beta = 0.12
insul_factor = 1.0 / (1.0 + beta * (R_roof_xps))
wall_factor = 0.98 if R_wall_xps > 0 else 1.00

FT2_PER_M2 = 10.7639
BTU_TO_J = 1055.06

area_ft2 = area_m2 * FT2_PER_M2
reduction_btu_per_ft2_base = 5833.0

reduction_btu_per_ft2 = reduction_btu_per_ft2_base * roof_mult * insul_factor * wall_factor
total_reduction_btu = area_ft2 * reduction_btu_per_ft2

kwh_saved = total_reduction_btu / (eer * 1000.0)
pln_saved = kwh_saved * price_pln
kg_co2_saved = kwh_saved * ef_kg_per_kwh
t_co2_saved = kg_co2_saved / 1000.0
gj_saved = (total_reduction_btu * BTU_TO_J) / 1e9

KG_PER_TREE_PER_YEAR = 22.0
KG_PER_CAR_KM = 0.2
trees_eq = kg_co2_saved / KG_PER_TREE_PER_YEAR if KG_PER_TREE_PER_YEAR > 0 else 0
km_eq = kg_co2_saved / KG_PER_CAR_KM if KG_PER_CAR_KM > 0 else 0
households_eq = kwh_saved / 2000.0
bulbs_eq = kwh_saved / 10.0

years = np.arange(1, 21)
kwh_yearly = np.full_like(years, kwh_saved, dtype=float)
pln_yearly = np.full_like(years, pln_saved, dtype=float)
tco2_yearly = np.full_like(years, t_co2_saved, dtype=float)
kwh_cum = np.cumsum(kwh_yearly)
pln_cum = np.cumsum(pln_yearly)
tco2_cum = np.cumsum(tco2_yearly)

# ---------- KPIs ----------
m1, m2, m3, m4 = st.columns(4)
m1.metric("Roczna oszczędność energii", f"{kwh_saved:.0f} kWh")
m2.metric("Roczna oszczędność kosztów", f"{pln_saved:.0f} zł")
m3.metric("Roczna redukcja CO₂", f"{kg_co2_saved:.0f} kg")
m4.metric("Redukcja chłodu", f"{gj_saved:.2f} GJ/rok")

# ---------- HELPER: nice ceil ----------
def nice_ceiling(x):
    if x <= 0:
        return 0
    import math
    exp = math.floor(math.log10(x))
    base = x / (10 ** exp)
    if base <= 1:
        nice = 1
    elif base <= 2:
        nice = 2
    elif base <= 5:
        nice = 5
    else:
        nice = 10
    return nice * (10 ** exp)

# ---------- CHARTS ----------
st.markdown("### 20-letnie oszczędności — kumulacja (większa skala)")
df_cum = pd.DataFrame({
    "Rok": years,
    "Energia (kWh)": kwh_cum,
    "Koszty (zł)": pln_cum,
    "CO₂ (t)": tco2_cum,
})

fig1 = px.line(df_cum, x="Rok", y=["Energia (kWh)", "Koszty (zł)", "CO₂ (t)"],
               markers=True, title="Kumulatywne oszczędności w czasie")

max_cum = float(np.nanmax([kwh_cum.max(), pln_cum.max(), tco2_cum.max()]))
target_max = nice_ceiling(max_cum * 1.25)
if not auto_scale:
    target_max = cum_max_override
fig1.update_yaxes(range=[0, target_max])
st.plotly_chart(fig1, use_container_width=True)

st.markdown("### Łatwe porównania dla klienta (roczne) — większe zakresy")
eq1, eq2 = st.columns(2)
with eq1:
    df_trees = pd.DataFrame({"Ekwiwalent": ["Posadzone drzewa (szt./rok)"], "Wartość": [trees_eq]})
    bar1 = px.bar(df_trees, x="Ekwiwalent", y="Wartość", text="Wartość", title="🌳 Posadzone drzewa")
    ymax = nice_ceiling(max(trees_eq * 1.5, trees_max_override if not auto_scale else trees_eq * 1.5))
    bar1.update_yaxes(range=[0, ymax])
    bar1.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    st.plotly_chart(bar1, use_container_width=True)

with eq2:
    df_km = pd.DataFrame({"Ekwiwalent": ["Uniknięte km samochodem (km/rok)"], "Wartość": [km_eq]})
    bar2 = px.bar(df_km, x="Ekwiwalent", y="Wartość", text="Wartość", title="🚗 Uniknięte kilometry")
    ymax2 = nice_ceiling(max(km_eq * 1.5, km_max_override if not auto_scale else km_eq * 1.5))
    bar2.update_yaxes(range=[0, ymax2])
    bar2.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    st.plotly_chart(bar2, use_container_width=True)

eq3, eq4 = st.columns(2)
with eq3:
    df_house = pd.DataFrame({"Ekwiwalent": ["Gospodarstwa domowe (szt./rok)"], "Wartość": [households_eq]})
    bar3 = px.bar(df_house, x="Ekwiwalent", y="Wartość", text="Wartość", title="🏠 Domowe zużycie energii")
    bar3.update_traces(texttemplate="%{text:.1f}", textposition="outside")
    st.plotly_chart(bar3, use_container_width=True)

with eq4:
    df_bulb = pd.DataFrame({"Ekwiwalent": ["Żarówki LED świecące rok (szt./rok)"], "Wartość": [bulbs_eq]})
    bar4 = px.bar(df_bulb, x="Ekwiwalent", y="Wartość", text="Wartość", title="💡 Żarówki LED przez rok")
    bar4.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    st.plotly_chart(bar4, use_container_width=True)

# ---------- PAYBACK ----------
st.markdown("### Opcjonalnie: czas zwrotu (payback)")
st.caption("Włącz, jeśli chcesz policzyć zwrot na podstawie kosztu powłoki.")
cost_on = st.checkbox("Włącz obliczanie czasu zwrotu (podaj koszt powłoki)")
if cost_on:
    unit_cost = st.number_input("Koszt powłoki (zł/m²)", min_value=0.0, value=50.0, step=5.0)
    capex = unit_cost * area_m2
    if pln_saved > 0:
        payback_years = capex / pln_saved
        st.info(f"Szacowany prosty czas zwrotu: {payback_years:.1f} lat (CAPEX {capex:.0f} zł / {pln_saved:.0f} zł/rok)")
    else:
        st.warning("Brak oszczędności kosztowych — nie można policzyć zwrotu.")

# ---------- DOWNLOAD ----------
st.markdown("---")
st.subheader("Pobierz wyniki")
summary = pd.DataFrame([{
    "Powierzchnia_m2": area_m2,
    "Rodzaj_dachu": roof_type,
    "Izolacja_dachu": roof_ins_choice,
    "Izolacja_scian": wall_ins_choice,
    "EER": eer,
    "Cena_energii_PLN_kWh": price_pln,
    "EF_kgCO2_kWh": ef_kg_per_kwh,
    "kWh_rok": kwh_saved,
    "PLN_rok": pln_saved,
    "tCO2_rok": t_co2_saved,
    "kWh_20lat": kwh_cum[-1],
    "PLN_20lat": pln_cum[-1],
    "tCO2_20lat": tco2_cum[-1],
}])
st.download_button("Pobierz podsumowanie (CSV)", summary.to_csv(index=False).encode("utf-8"),
                   "kalkulator_dachu_podsumowanie.csv", "text/csv")
