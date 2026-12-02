import plotly.express as px

# ---------------------gráfico de treemap auto escalable en pantalla--------------
def maptab3(data111_f, data222_f):
    
    fig1 = px.treemap(data111_f, path=['Administración', 'Grupo funcional'], values='Millones euros')

    fig1.update_traces(
        texttemplate="%{label}<br>%{value:,.1f} M€",
        textposition="middle center"
    )

    fig1.update_traces(root_color="lightgrey")
    fig1.update_layout(margin = dict(t=50, l=25, r=25, b=25))
    #fig1.show()


    fig2 = px.treemap(data222_f, path=['Administración', 'Grupo funcional'], values='Millones euros')

    fig2.update_traces(
        texttemplate="%{label}<br>%{value:,.1f} M€",
        textposition="middle center"
    )

    fig2.update_traces(root_color="lightgrey")
    fig2.update_layout(margin = dict(t=50, l=25, r=25, b=25))
    #fig2.show()
    
    return (fig1, fig2)
