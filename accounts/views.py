from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import RegistroForm
from .roles import rol_de


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Cuenta creada correctamente. ¡Bienvenido/a!")
            return redirect("inicio")
    else:
        form = RegistroForm()

    return render(request, "registration/registro.html", {"form": form})


@login_required
def inicio(request):
    return redirect("ticket_lista")