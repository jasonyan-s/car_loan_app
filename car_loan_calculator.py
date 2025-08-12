import streamlit as st
import pandas as pd
import numpy as np
from scipy.optimize import fsolve
import numpy_financial as npf

st.title("Loan Interest Rate Calculator")
st.subheader("Calculate Implied Annual Interest Rate")

# Default values from the loan document
st.sidebar.header("Loan Parameters")
amount_financed = st.sidebar.number_input("Amount Financed ($)", value=49761.00, format="%.2f")
monthly_payment = st.sidebar.number_input("Monthly Payment ($)", value=632.14, format="%.2f")
term_months = st.sidebar.number_input("Term (months)", value=60, format="%d")
residual_value = st.sidebar.number_input("Residual Value ($)", value=30231.24, format="%.2f")

st.write("### Loan Details")
col1, col2 = st.columns(2)
with col1:
    st.metric("Amount Financed", f"${amount_financed:,.2f}")
    st.metric("Monthly Payment", f"${monthly_payment:,.2f}")
with col2:
    st.metric("Term", f"{term_months} months")
    st.metric("Residual Value", f"${residual_value:,.2f}")

st.write("## Results")

def pv_formula(rate, payment, n_periods, residual):
    """Calculate present value of payments plus residual"""
    if rate == 0:
        return payment * n_periods + residual
    
    pv_payments = payment * (1 - (1 + rate)**(-n_periods)) / rate
    pv_residual = residual / (1 + rate)**n_periods
    return pv_payments + pv_residual

def goal_seek_function(monthly_rate):
    """Function to minimize - difference between calculated PV and actual amount financed"""
    calculated_pv = pv_formula(monthly_rate[0], monthly_payment, term_months, residual_value)
    return calculated_pv - amount_financed

# Solve for monthly rate
try:
    monthly_rate_solution = fsolve(goal_seek_function, 0.01)[0]  # Initial guess of 1% monthly
    annual_rate_goalseek = monthly_rate_solution * 12
    
    st.metric("Monthly Rate", f"{monthly_rate_solution:.4f} ({monthly_rate_solution*100:.2f}%)")
    st.metric("Annual Rate", f"{annual_rate_goalseek:.4f} ({annual_rate_goalseek*100:.2f}%)")
    
except:
    st.error("Goal seek method failed to converge")
    monthly_rate_solution = None
    annual_rate_goalseek = None

# Amortization Schedule
st.write("## Loan Amortization Schedule")
if monthly_rate_solution is not None:
    if st.checkbox("Show Amortization Schedule"):
        
        # Create amortization schedule
        schedule_data = []
        balance = amount_financed
        
        for month in range(1, term_months + 1):
            interest_payment = balance * monthly_rate_solution
            
            if month == term_months:
                # Last payment includes residual
                principal_payment = balance - residual_value
                total_payment = principal_payment + interest_payment + residual_value
                balance = 0
            else:
                principal_payment = monthly_payment - interest_payment
                total_payment = monthly_payment
                balance -= principal_payment
            
            schedule_data.append({
                'Month': month,
                'Beginning Balance': balance + principal_payment if month < term_months else residual_value + principal_payment,
                'Payment': total_payment,
                'Interest': interest_payment,
                'Principal': principal_payment,
                'Ending Balance': balance
            })
        
        schedule_df = pd.DataFrame(schedule_data)
        
        # Format for display
        for col in ['Beginning Balance', 'Payment', 'Interest', 'Principal', 'Ending Balance']:
            schedule_df[col] = schedule_df[col].apply(lambda x: f"${x:,.2f}")
        
        st.dataframe(schedule_df)
        
        # Summary statistics
        total_payments = monthly_payment * (term_months - 1) + schedule_data[-1]['Payment']
        total_interest = sum([row['Interest'] for row in schedule_data[:-1]]) + schedule_data[-1]['Interest']
        
        st.write("### Summary")
        st.write(f"Total of all payments: ${total_payments:,.2f}")
        st.write(f"Total interest paid: ${total_interest:,.2f}")
        st.write(f"Residual value returned: ${residual_value:,.2f}")

# Formula explanation
st.write("## Formula Used")
st.latex(r'''
PV = A \left[ \frac{1-(1+r)^{-n}}{r} \right] + \frac{\text{Residual}}{(1+r)^n}
''')

st.write("Where:")
st.write("- PV = Present Value (Amount Financed)")
st.write("- A = Monthly Payment")
st.write("- r = Monthly interest rate")
st.write("- n = Number of periods (months)")
st.write("- Annual Rate = r × 12")

st.write("---")
st.write("*Note: This calculator assumes monthly compounding and that the residual value is paid at the end of the loan term.*")