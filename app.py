from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import os
from werkzeug.utils import secure_filename
import pymysql

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.secret_key = 'super_secret_key'  # Necesario para flash messages

# Función para conectarse a la base de datos
def connect_to_db():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='',
        db='adopcion',
        cursorclass=pymysql.cursors.DictCursor
    )

@app.route('/')
def inicio():
    return render_template('index.html')

@app.route('/registrar', methods=['GET', 'POST'])
def registrar():
    if request.method == 'POST':
        nombre = request.form['nombre']
        especie = request.form['especie']
        edad = request.form['edad']
        ciudad = request.form['ciudad']
        descripcion = request.form['descripcion']
        imagen = request.files['imagen']

        nombre_imagen = None
        if imagen and imagen.filename:
            nombre_imagen = secure_filename(imagen.filename)
            ruta_imagen = os.path.join(app.config['UPLOAD_FOLDER'], nombre_imagen)
            imagen.save(ruta_imagen)

        db = connect_to_db()
        try:
            with db.cursor() as cursor:
                sql = """
                    INSERT INTO mascotas (nombre, especie, edad, ciudad, descripcion, imagen, adoptado)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (nombre, especie, edad, ciudad, descripcion, nombre_imagen, 0))
                db.commit()
                flash(f'Mascota {nombre} registrada exitosamente!', 'success')
        except Exception as e:
            db.rollback()
            flash(f'Error al registrar mascota: {e}', 'danger')
        finally:
            db.close()
        return redirect(url_for('explorar'))
    return render_template('registrar.html')

@app.route('/explorar')
def explorar():
    db = connect_to_db()
    mascotas = []
    try:
        with db.cursor() as cursor:
            # Ahora seleccionamos TODAS las mascotas, la lógica de "agotada" se manejará en el frontend
            cursor.execute("SELECT * FROM mascotas")
            mascotas = cursor.fetchall()
    except Exception as e:
        flash(f'Error al cargar mascotas: {e}', 'danger')
    finally:
        db.close()
    return render_template('explorar.html', mascotas=mascotas)

@app.route('/mascota_detalles/<int:id>')
def mascota_detalles(id):
    db = connect_to_db()
    mascota_info = None
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT id, nombre, especie, edad, ciudad, descripcion, imagen, adoptado FROM mascotas WHERE id = %s", (id,))
            mascota_info = cursor.fetchone()
            if mascota_info:
                # Añadir detalles específicos (ejemplos, puedes obtenerlos de la DB si los añades)
                mascota_info['vacunas_al_dia'] = True
                mascota_info['desparasitada'] = True
                mascota_info['temperamento'] = 'Juguetón y amigable'
                mascota_info['salud'] = 'Excelente'
            else:
                return jsonify({'error': 'Mascota no encontrada'}), 404
    except Exception as e:
        return jsonify({'error': f'Error al obtener detalles: {e}'}), 500
    finally:
        db.close()
    return jsonify(mascota_info)

@app.route('/adoptar/<int:id>', methods=['POST'])
def adoptar_mascota(id):
    db = connect_to_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT nombre, adoptado FROM mascotas WHERE id = %s", (id,))
            mascota = cursor.fetchone()
            if mascota:
                if mascota['adoptado'] == 0:
                    cursor.execute("UPDATE mascotas SET adoptado = 1 WHERE id = %s", (id,))
                    db.commit()
                    # Devolvemos el ID de la mascota para que el frontend pueda actualizar la tarjeta específica
                    return jsonify({'success': True, 'message': f'¡Felicidades! Has "adoptado" a {mascota["nombre"]}. ¡Pronto estará en su nuevo hogar!', 'pet_id': id})
                else:
                    return jsonify({'success': False, 'message': 'Esta mascota ya ha sido adoptada.'})
            else:
                return jsonify({'success': False, 'message': 'Mascota no encontrada.'})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'message': f'Error al intentar adoptar la mascota: {e}'})
    finally:
        db.close()

# RUTA PARA EDITAR UNA MASCOTA
@app.route('/editar/<int:id>', methods=['GET', 'POST'])
def editar(id):
    db = connect_to_db()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM mascotas WHERE id = %s', (id,))
    mascota = cursor.fetchone()
    
    if not mascota:
        flash('Mascota no encontrada.', 'danger')
        db.close()
        return redirect(url_for('explorar'))

    if request.method == 'POST':
        # Procesar la actualización
        nombre = request.form['nombre']
        especie = request.form['especie']
        edad = request.form['edad']
        ciudad = request.form['ciudad']
        descripcion = request.form['descripcion']
        
        # Opcional: manejar la imagen si se sube una nueva
        # imagen_actual = mascota['imagen']
        # if 'imagen' in request.files and request.files['imagen'].filename:
        #     imagen = request.files['imagen']
        #     nombre_imagen = secure_filename(imagen.filename)
        #     ruta_imagen = os.path.join(app.config['UPLOAD_FOLDER'], nombre_imagen)
        #     imagen.save(ruta_imagen)
        #     imagen_a_guardar = nombre_imagen
        # else:
        #     imagen_a_guardar = imagen_actual

        try:
            cursor.execute("""
                UPDATE mascotas
                SET nombre = %s, especie = %s, edad = %s, ciudad = %s, descripcion = %s
                WHERE id = %s
            """, (nombre, especie, edad, ciudad, descripcion, id))
            db.commit()
            flash(f'Mascota "{nombre}" actualizada exitosamente!', 'success')
        except Exception as e:
            db.rollback()
            flash(f'Error al actualizar mascota: {e}', 'danger')
        finally:
            db.close()
        return redirect(url_for('explorar'))
    
    db.close()
    # Si es GET, renderizar el formulario con los datos de la mascota
    return render_template('editar.html', mascota=mascota)

# RUTA PARA ELIMINAR UNA MASCOTA
@app.route('/eliminar/<int:id>', methods=['POST'])
def eliminar(id):
    db = connect_to_db()
    cursor = db.cursor()
    
    # Obtener el nombre de la mascota para el mensaje de confirmación
    cursor.execute('SELECT nombre FROM mascotas WHERE id = %s', (id,))
    mascota_nombre = cursor.fetchone()
    
    if not mascota_nombre:
        flash('Mascota no encontrada.', 'danger')
        db.close()
        return redirect(url_for('explorar'))

    try:
        # Eliminar la mascota
        cursor.execute('DELETE FROM mascotas WHERE id = %s', (id,))
        db.commit()
        flash(f'Mascota "{mascota_nombre["nombre"]}" eliminada exitosamente.', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error al eliminar mascota: {e}', 'danger')
    finally:
        db.close()
    
    return redirect(url_for('explorar'))

if __name__ == '__main__':
    app.run(debug=True, port=5020)