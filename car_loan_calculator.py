import streamlit as st
import pandas as pd
import numpy as np
from scipy.optimize import fsolve
import numpy_financial as npf
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go

st.title("Loan Interest Rate Calculator")
st.subheader("Calculate Implied Annual Interest Rate")

# Default values from the loan document
st.sidebar.header("Loan Parameters")

# Payment period selection
payment_period = st.sidebar.selectbox(
    "Payment Period",
    ["Monthly", "Quarterly", "Semi-Annual", "Annual"],
    index=0
)

# Map payment periods to frequency
period_mapping = {
    "Monthly": {"months": 1, "per_year": 12},
    "Quarterly": {"months": 3, "per_year": 4},
    "Semi-Annual": {"months": 6, "per_year": 2},
    "Annual": {"months": 12, "per_year": 1}
}

periods_per_year = period_mapping[payment_period]["per_year"]
months_per_period = period_mapping[payment_period]["months"]

amount_financed = st.sidebar.number_input("Amount Financed ($)", value=49761.00, format="%.2f")

# Adjust payment input label and default based on period
if payment_period == "Monthly":
    payment_default = 632.14
    payment_label = "Monthly Payment ($)"
elif payment_period == "Quarterly":
    payment_default = 632.14 * 3  # Approximate quarterly payment
    payment_label = "Quarterly Payment ($)"
elif payment_period == "Semi-Annual":
    payment_default = 632.14 * 6  # Approximate semi-annual payment
    payment_label = "Semi-Annual Payment ($)"
else:  # Annual
    payment_default = 632.14 * 12  # Approximate annual payment
    payment_label = "Annual Payment ($)"

payment_amount = st.sidebar.number_input(payment_label, value=payment_default, format="%.2f")

# Convert term to periods
term_months = st.sidebar.number_input("Total Term (months)", value=60, format="%d")
term_periods = term_months // months_per_period

residual_value = st.sidebar.number_input("Residual Value ($)", value=30231.24, format="%.2f")

st.write("### Loan Details")
col1, col2 = st.columns(2)
with col1:
    st.metric("Amount Financed", f"${amount_financed:,.2f}")
    st.metric(f"{payment_period} Payment", f"${payment_amount:,.2f}")
with col2:
    st.metric("Term", f"{term_months} months ({term_periods} {payment_period.lower()} periods)")
    st.metric("Residual Value", f"${residual_value:,.2f}")

st.write("## Results")

def pv_formula(rate, payment, n_periods, residual):
    """Calculate present value of payments plus residual"""
    if rate == 0:
        return payment * n_periods + residual
    
    pv_payments = payment * (1 - (1 + rate)**(-n_periods)) / rate
    pv_residual = residual / (1 + rate)**n_periods
    return pv_payments + pv_residual

def goal_seek_function(period_rate):
    """Function to minimize - difference between calculated PV and actual amount financed"""
    calculated_pv = pv_formula(period_rate[0], payment_amount, term_periods, residual_value)
    return calculated_pv - amount_financed

def calculate_payment_for_rate(annual_rate, amount_financed, term_periods, residual_value, periods_per_year):
    """Calculate payment amount for a given annual interest rate"""
    period_rate = annual_rate / periods_per_year
    
    if period_rate == 0:
        return (amount_financed - residual_value) / term_periods
    
    # Calculate payment using formula: PMT = (PV - FV/(1+r)^n) * r / (1-(1+r)^-n)
    pv_residual = residual_value / (1 + period_rate)**term_periods
    pv_payments = amount_financed - pv_residual
    payment = pv_payments * period_rate / (1 - (1 + period_rate)**(-term_periods))
    
    return payment

# Solve for period rate
try:
    period_rate_solution = fsolve(goal_seek_function, 0.01)[0]  # Initial guess of 1% per period
    annual_rate_goalseek = period_rate_solution * periods_per_year
    
    st.metric(f"{payment_period} Rate", f"{period_rate_solution:.4f} ({period_rate_solution*100:.2f}%)")
    st.metric("Annual Rate", f"{annual_rate_goalseek:.4f} ({annual_rate_goalseek*100:.2f}%)")
    
except:
    st.error("Goal seek method failed to converge")
    period_rate_solution = None
    annual_rate_goalseek = None

# Payment vs Interest Rate Graph
st.write("## Payment Amount vs Interest Rate")

# Generate data for the graph
annual_rates = np.linspace(0.01, 0.25, 100)  # 1% to 25% annual rates
payments = []

for rate in annual_rates:
    try:
        payment = calculate_payment_for_rate(rate, amount_financed, term_periods, residual_value, periods_per_year)
        payments.append(payment)
    except:
        payments.append(None)

# Create DataFrame for plotting
graph_df = pd.DataFrame({
    'Annual Interest Rate (%)': annual_rates * 100,
    f'{payment_period} Payment ($)': payments
})

# Create interactive plot with Plotly
fig = go.Figure()

# Add the curve
fig.add_trace(go.Scatter(
    x=graph_df['Annual Interest Rate (%)'],
    y=graph_df[f'{payment_period} Payment ($)'],
    mode='lines',
    name='Payment vs Rate',
    line=dict(color='blue', width=2)
))

# Add current point if calculation was successful
if annual_rate_goalseek is not None:
    fig.add_trace(go.Scatter(
        x=[annual_rate_goalseek * 100],
        y=[payment_amount],
        mode='markers',
        name='Current Loan',
        marker=dict(color='red', size=10)
    ))

# Update layout
fig.update_layout(
    title=f'{payment_period} Payment Amount vs Annual Interest Rate',
    xaxis_title='Annual Interest Rate (%)',
    yaxis_title=f'{payment_period} Payment Amount ($)',
    hovermode='x unified',
    showlegend=True,
    height=500
)

# Format y-axis as currency
fig.update_yaxes(tickformat='$,.0f')

st.plotly_chart(fig, use_container_width=True)

# Add some analysis text
st.write("### Graph Analysis")
if annual_rate_goalseek is not None:
    st.write(f"📍 **Your current loan** (red dot): {annual_rate_goalseek*100:.2f}% annual rate requires ${payment_amount:,.2f} {payment_period.lower()} payments")

st.write("**Key insights:**")
st.write("- Higher interest rates require higher payment amounts")
st.write("- The relationship is non-linear - small rate changes at higher rates have larger payment impacts")
st.write("- This graph helps visualize how sensitive your payment is to interest rate changes")

# Amortization Schedule
st.write("## Loan Amortization Schedule")
if period_rate_solution is not None:
    if st.checkbox("Show Amortization Schedule"):
        
        # Create amortization schedule
        schedule_data = []
        balance = amount_financed
        
        for period in range(1, term_periods + 1):
            interest_payment = balance * period_rate_solution
            
            if period == term_periods:
                # Last payment includes residual
                principal_payment = balance - residual_value
                total_payment = principal_payment + interest_payment + residual_value
                balance = 0
            else:
                principal_payment = payment_amount - interest_payment
                total_payment = payment_amount
                balance -= principal_payment
            
            schedule_data.append({
                'Period': period,
                'Beginning Balance': balance + principal_payment if period < term_periods else residual_value + principal_payment,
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
        total_payments = payment_amount * (term_periods - 1) + schedule_data[-1]['Payment']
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
st.write(f"- PV = Present Value (Amount Financed)")
st.write(f"- A = {payment_period} Payment")
st.write(f"- r = {payment_period} interest rate")
st.write(f"- n = Number of periods ({payment_period.lower()} periods)")
st.write("- Annual Rate = r × periods per year")

st.write("---")
st.write(f"*Note: This calculator assumes {payment_period.lower()} compounding and that the residual value is paid at the end of the loan term.*")