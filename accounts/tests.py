from io import StringIO

from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .roles import GRUPO_TECNICOS, es_administrador, es_tecnico, rol_de

CLAVE = "Clave#Segura-2026"


def crear_usuarios(cls):
    """Crea un usuario de cada tipo y los guarda como atributos de la clase."""
    grupo, _ = Group.objects.get_or_create(name=GRUPO_TECNICOS)
    cls.usuario = User.objects.create_user("usuario", password=CLAVE)
    cls.tecnico = User.objects.create_user("tecnico", password=CLAVE)
    cls.tecnico.groups.add(grupo)
    cls.staff = User.objects.create_user("staff", password=CLAVE, is_staff=True)
    cls.superusuario = User.objects.create_superuser("super", "super@example.com", CLAVE)


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
class RolesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_usuarios(cls)

    def test_nombre_del_grupo_de_tecnicos(self):
        self.assertEqual(GRUPO_TECNICOS, "Técnicos")

    def test_usuario_normal(self):
        self.assertEqual(rol_de(self.usuario), "Usuario")
        self.assertFalse(es_tecnico(self.usuario))
        self.assertFalse(es_administrador(self.usuario))

    def test_tecnico(self):
        self.assertEqual(rol_de(self.tecnico), "Técnico")
        self.assertTrue(es_tecnico(self.tecnico))
        self.assertFalse(es_administrador(self.tecnico))

    def test_staff_es_administrador_y_cuenta_como_tecnico(self):
        self.assertEqual(rol_de(self.staff), "Administrador")
        self.assertTrue(es_administrador(self.staff))
        self.assertTrue(es_tecnico(self.staff))

    def test_superusuario_es_administrador(self):
        self.assertEqual(rol_de(self.superusuario), "Administrador")
        self.assertTrue(es_tecnico(self.superusuario))

    def test_usuario_anonimo_no_tiene_rol_especial(self):
        anonimo = AnonymousUser()
        self.assertFalse(es_tecnico(anonimo))
        self.assertFalse(es_administrador(anonimo))


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------
class RegistroTests(TestCase):
    def datos(self, **extra):
        datos = {
            "username": "nueva",
            "email": "nueva@example.com",
            "password1": CLAVE,
            "password2": CLAVE,
        }
        datos.update(extra)
        return datos

    def test_la_pagina_de_registro_carga(self):
        resp = self.client.get(reverse("registro"))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "registration/registro.html")

    def test_registro_correcto_crea_un_usuario_normal_y_abre_sesion(self):
        resp = self.client.post(reverse("registro"), self.datos())
        self.assertRedirects(resp, reverse("inicio"), fetch_redirect_response=False)

        usuario = User.objects.get(username="nueva")
        self.assertEqual(usuario.email, "nueva@example.com")
        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertEqual(usuario.groups.count(), 0)  # nadie se registra como técnico
        self.assertEqual(rol_de(usuario), "Usuario")
        self.assertEqual(int(self.client.session["_auth_user_id"]), usuario.pk)

    def test_el_correo_es_obligatorio(self):
        resp = self.client.post(reverse("registro"), self.datos(email=""))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="nueva").exists())

    def test_las_contrasenas_deben_coincidir(self):
        resp = self.client.post(reverse("registro"), self.datos(password2="otra-distinta-123"))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="nueva").exists())

    def test_contrasena_demasiado_comun_se_rechaza(self):
        resp = self.client.post(
            reverse("registro"), self.datos(password1="12345678", password2="12345678")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="nueva").exists())

    def test_nombre_de_usuario_repetido_se_rechaza(self):
        User.objects.create_user("nueva", password=CLAVE)
        resp = self.client.post(reverse("registro"), self.datos())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.filter(username="nueva").count(), 1)

    def test_quien_ya_tiene_sesion_no_ve_el_registro(self):
        usuario = User.objects.create_user("ya_dentro", password=CLAVE)
        self.client.force_login(usuario)
        resp = self.client.get(reverse("registro"))
        self.assertRedirects(resp, reverse("inicio"), fetch_redirect_response=False)


# ---------------------------------------------------------------------------
# Inicio de sesión y cierre de sesión
# ---------------------------------------------------------------------------
class LoginLogoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_usuarios(cls)

    def test_login_correcto(self):
        resp = self.client.post(reverse("login"), {"username": "usuario", "password": CLAVE})
        self.assertRedirects(resp, reverse("inicio"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.usuario.pk)

    def test_login_con_contrasena_incorrecta(self):
        resp = self.client.post(reverse("login"), {"username": "usuario", "password": "mala"})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_cierra_la_sesion_y_vuelve_al_login(self):
        self.client.force_login(self.usuario)
        resp = self.client.post(reverse("logout"))
        self.assertRedirects(resp, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_no_funciona_con_get(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)


class InicioTests(TestCase):
    def test_anonimo_va_al_login(self):
        resp = self.client.get(reverse("inicio"))
        self.assertRedirects(resp, f"{reverse('login')}?next={reverse('inicio')}")

    def test_con_sesion_redirige_a_la_lista_de_tickets(self):
        usuario = User.objects.create_user("persona", password=CLAVE)
        self.client.force_login(usuario)
        resp = self.client.get(reverse("inicio"))
        self.assertRedirects(resp, reverse("ticket_lista"))


# ---------------------------------------------------------------------------
# Menú lateral (comprueba también el procesador de contexto de settings.py)
# ---------------------------------------------------------------------------
class MenuLateralTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_usuarios(cls)

    def pagina(self, usuario):
        self.client.force_login(usuario)
        return self.client.get(reverse("ticket_lista"))

    def test_usuario_normal_no_ve_el_menu_del_equipo(self):
        resp = self.pagina(self.usuario)
        self.assertContains(resp, "Mis tickets")
        self.assertContains(resp, "<small>Usuario</small>", html=False)
        self.assertNotContains(resp, "Equipo técnico")
        self.assertNotContains(resp, "Administración")

    def test_tecnico_ve_panel_pero_no_administracion(self):
        resp = self.pagina(self.tecnico)
        self.assertContains(resp, "Equipo técnico")
        self.assertContains(resp, "<small>Técnico</small>", html=False)
        self.assertNotContains(resp, "Administración")

    def test_administrador_ve_todo(self):
        resp = self.pagina(self.staff)
        self.assertContains(resp, "Equipo técnico")
        self.assertContains(resp, "Administración")
        self.assertContains(resp, "<small>Administrador</small>", html=False)


# ---------------------------------------------------------------------------
# Comando crear_roles
# ---------------------------------------------------------------------------
class CrearRolesTests(TestCase):
    def test_crea_el_grupo_y_es_repetible(self):
        Group.objects.filter(name=GRUPO_TECNICOS).delete()

        salida = StringIO()
        call_command("crear_roles", stdout=salida)
        self.assertTrue(Group.objects.filter(name=GRUPO_TECNICOS).exists())
        self.assertIn("creado", salida.getvalue())

        salida = StringIO()
        call_command("crear_roles", stdout=salida)
        self.assertEqual(Group.objects.filter(name=GRUPO_TECNICOS).count(), 1)
        self.assertIn("ya existía", salida.getvalue())