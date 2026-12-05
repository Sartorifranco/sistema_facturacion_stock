from django.contrib.auth.hashers import identify_hasher, make_password
from django.db import migrations


def es_hash_de_django(valor):
    try:
        identify_hasher(valor).decode(valor)
    except Exception:
        return False
    return True


def hashear_contrasenas(apps, schema_editor):
    UsuarioSistema = apps.get_model('usuarios_sistema', 'UsuarioSistema')
    db_alias = schema_editor.connection.alias
    for usuario in UsuarioSistema.objects.using(db_alias).only('pk', 'contraseña_hash'):
        if not es_hash_de_django(usuario.contraseña_hash):
            usuario.contraseña_hash = make_password(usuario.contraseña_hash)
            usuario.save(update_fields=['contraseña_hash'])


class Migration(migrations.Migration):

    dependencies = [
        ('usuarios_sistema', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(hashear_contrasenas, migrations.RunPython.noop),
    ]
