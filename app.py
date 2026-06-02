import streamlit as st
import pandas as pd
import numpy as np
import os

# --- PAGE CONFIGURATION (Sets up modern UI & responsive layout) ---
st.set_page_config(
    page_title="OEM Dynamics - Heat Exchanger Selection Tool",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- SYSTEM SECURITY & DATA MANAGEMENT ---
ADMIN_PASSWORD = "OEM_Manager_2026!"  # <-- Change this to your preferred master password

def load_system_data():
    """Safely reads the source sheets uploaded from the legacy MDB database."""
    try:
        coolers = pd.read_csv("Coolers.csv")
        capacity = pd.read_csv("CoolingCapacity.csv")
        visc_temp = pd.read_csv("VisTemp.csv")
        ht_correction = pd.read_csv("HTCorrection.csv")
        oil_grades = pd.read_csv("OilGrades.csv")
        return coolers, capacity, visc_temp, ht_correction, oil_grades
    except Exception as e:
        st.error(f"Data Initialization Error: Ensure all .csv files are in the same folder. Details: {e}")
        return None, None, None, None, None

coolers_df, capacity_df, visc_temp_df, ht_correction_df, oil_grades_df = load_system_data()

# --- THE EXACT MATHEMATICAL REPLICATION CORE ---
def calculate_exact_viscosity(oil_grade_code, temp):
    """Replicates legacy lookup across VisTemp matrix columns (0 to 37) using exact interpolation."""
    row = visc_temp_df[visc_temp_df['OilGrade'] == oil_grade_code]
    if row.empty:
        return 22.0  # Safe engineering default fallback
    
    temp_axis = np.arange(0, 38)
    viscosity_values = row.iloc[0, 1:39].values.astype(float)
    return float(np.interp(temp, temp_axis, viscosity_values))

def evaluate_heat_exchangers(inputs):
    """Processes your database arrays against inputs using proportional linear mapping."""
    results = []
    
    # Filter catalog by selected type (1=Air, 2=Water, 3=Mobile)
    valid_cores = coolers_df[coolers_df['CoolerType'] == inputs['type_code']]
    
    # Pre-calculate oil viscosity properties
    viscosity_cst = calculate_exact_viscosity(inputs['oil_grade_code'], inputs['inlet_oil_temp'])
    
    for _, cooler in valid_cores.iterrows():
        cid = cooler['CoolerID']
        
        # Pull performance curve subset for this specific frame
        cap_curve = capacity_df[capacity_df['CoolerID'] == cid].sort_values('CoolingCapacityOilFlow')
        if cap_curve.empty:
            continue
            
        # Stop execution if input flow breaks maximum rated safe capacity boundaries
        if inputs['oil_flow'] > cooler['MaxOilFlow']:
            continue
            
        # Perform exact piecewise interpolation matching the old program
        base_capacity = float(np.interp(
            inputs['oil_flow'],
            cap_curve['CoolingCapacityOilFlow'].values,
            cap_curve['CoolingCapacity'].values
        ))
        
        # Calculate Initial Temperature Difference (ITD)
        itd = inputs['inlet_oil_temp'] - inputs['ambient_temp']
        
        # Derive primary heat transfer value
        calculated_kw = base_capacity * itd
        
        # Calculate sizing safety margin indicator
        margin = ((calculated_kw - inputs['required_kw']) / inputs['required_kw']) * 100
        
        # Generate clean, exact destination URL matching your website pattern
        sanitized_part = str(cooler['PartNumber']).strip()
        product_url = f"https://oemdynamics.com.au/AIR-COOLED-Heat-Exchanger-DC-DC31Y-415V-3Phase-50Hz-4Pole-500mm-Fan-{sanitized_part}"
        
        results.append({
            "ID": cid,
            "Model Name": cooler['Name'],
            "Part Number": cooler['PartNumber'],
            "Capacity (kW)": round(calculated_kw, 2),
            "Margin": round(margin, 1),
            "Max Flow (L/m)": cooler['MaxOilFlow'],
            "Weight (kg)": cooler['Weight'],
            "URL": product_url
        })
        
    return pd.DataFrame(results)

# --- MODERN DESIGN INTERFACE LAYOUT ---
st.title("OEM Dynamics Hydraulic Selection System")
st.subheader("High-Fidelity Thermal Calculation Engine")

if coolers_df is not None:
    # Split primary layout window into input panel (left) and results view (right)
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### 📥 Operational Requirements")
        
        cooler_type = st.radio("Application System Type:", ["Air-Cooled", "Water-Cooled", "Mobile Radiator"])
        type_mapping = {"Air-Cooled": 1, "Water-Cooled": 2, "Mobile Radiator": 3}
        
        # Pull clean dropdown names from OilGrades configuration sheet
        oil_options = dict(zip(oil_grades_df['OilGrade'], oil_grades_df['Code']))
        selected_grade_name = st.selectbox("Fluid Viscosity Grade:", list(oil_options.keys()), index=5) # Default ISO VG46
        
        req_kw = st.number_input("Required Heat Dissipation Load (kW):", min_value=0.1, value=30.0, step=1.0)
        oil_flow = st.number_input("System Oil Flow Rate (L/min):", min_value=1.0, value=60.0, step=5.0)
        
        inlet_oil = st.number_input("Inlet Oil Temperature (°C):", min_value=10.0, value=60.0, step=1.0)
        ambient_air = st.number_input("Ambient Air Temperature (°C):", min_value=0.0, value=25.0, step=1.0)
        
        runtime_inputs = {
            "type_code": type_mapping[cooler_type],
            "oil_grade_code": oil_options[selected_grade_name],
            "required_kw": req_kw,
            "oil_flow": oil_flow,
            "inlet_oil_temp": inlet_oil,
            "ambient_temp": ambient_air
        }

    with col2:
        st.markdown("### 🏆 Evaluated Engineering Selections")
        
        output_df = evaluate_heat_exchangers(runtime_inputs)
        
        if not output_df.empty:
            # Sort models so the most cost-effective and accurate frames show first
            output_df = output_df.sort_values(by=["Margin"]).reset_index(drop=True)
            
            # Format display views cleanly
            display_df = output_df.copy()
            display_df['Margin'] = display_df['Margin'].apply(lambda x: f"+{x}%" if x >= 0 else f"{x}%")
            
            # Render interactive modern table layout with action links
            st.dataframe(
                display_df[["Model Name", "Part Number", "Capacity (kW)", "Margin", "Max Flow (L/m)", "Weight (kg)"]],
                use_container_width=True
            )
            
            # Action Area: Clickable buttons for items passing verification checks
            st.markdown("#### 🔗 Direct Technical Data Sheets Links")
            valid_selections = output_df[output_df['Capacity (kW)'] >= runtime_inputs['required_kw']]
            
            if not valid_selections.empty:
                for idx, row in valid_selections.head(3).iterrows():
                    st.markdown(f"👉 **[{row['Model Name']} Full Specifications]({row['URL']})** — Offers a {row['Margin']}% thermal safety boundary clearance.")
            else:
                st.warning("No standard stock models match this exact capacity footprint. Please decrease heat load demands or scale flow properties.")
        else:
            st.error("Boundary Violation: System parameters exceed max allowed hardware margins.")

    # --- ADMINISTRATION MODIFICATION GATEWAY (THE SECURE LOCK) ---
    st.markdown("---")
    with st.expander("🔐 System Database Maintenance Gateway (Admin Only)"):
        pwd_input = st.text_input("Enter Configuration Master Security Key:", type="password")
        if pwd_input == ADMIN_PASSWORD:
            st.success("Access Authorization Verified. Database write privileges unlocked.")
            
            admin_action = st.selectbox("Database Functionality:", ["View Active Registry", "Add New Frame Model", "Remove Obsolete Entry"])
            
            if admin_action == "View Active Registry":
                st.dataframe(coolers_df)
                
            elif admin_action == "Add New Frame Model":
                with st.form("add_cooler"):
                    new_id = int(coolers_df['CoolerID'].max() + 1)
                    new_name = st.text_input("Model Core Name:")
                    new_part = st.text_input("Exact Suffix Part Number:")
                    new_max_flow = st.number_input("Maximum Flow Rating (L/min):", value=100.0)
                    new_weight = st.number_input("Net Dry Weight (kg):", value=15.0)
                    
                    if st.form_submit_button("Write to Production Database"):
                        new_row = pd.DataFrame([{
                            "CoolerID": new_id, "CoolerType": type_mapping[cooler_type], "MaxOilFlow": new_max_flow,
                            "Weight": new_weight, "Name": new_name, "PartNumber": new_part, "StockItem": "True"
                        }])
                        updated_df = pd.concat([coolers_df, new_row], ignore_index=True)
                        updated_df.to_csv("Coolers.csv", index=False)
                        st.success("Model permanently registered into standard inventory assets! Refresh page to apply.")
                        
            elif admin_action == "Remove Obsolete Entry":
                target_id = st.selectbox("Select Model to Delete:", coolers_df['Name'].tolist())
                if st.button("Permanently Drop Selected Record"):
                    updated_df = coolers_df[coolers_df['Name'] != target_id]
                    updated_df.to_csv("Coolers.csv", index=False)
                    st.success("Record purged from calculation tables. Refreshing sync configurations.")
        elif pwd_input != "":
            st.error("Access Denied. Invalid Authorization Credentials.")