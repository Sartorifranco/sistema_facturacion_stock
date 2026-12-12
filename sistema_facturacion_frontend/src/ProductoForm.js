import React, { useState, useEffect } from 'react';
import axios from 'axios';

function ProductoForm({ onProductoAdded, productoToEdit, onCancelEdit }) {
  // Estado para los campos del formulario
  const [nombre, setNombre] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [precio, setPrecio] = useState('');
  const [stock, setStock] = useState('');
  const [idCategoria, setIdCategoria] = useState('');
  const [categorias, setCategorias] = useState([]); // Para cargar las categorías disponibles
  const [error, setError] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);

  // Cargar categorías al iniciar el componente
  useEffect(() => {
    const fetchCategorias = async () => {
      try {
        const response = await axios.get('http://127.0.0.1:8000/api/categorias/');
        setCategorias(response.data.results ?? response.data);
      } catch (err) {
        console.error("Error al cargar categorías:", err);
        setError('Error al cargar las categorías.');
      }
    };
    fetchCategorias();
  }, []);

  // Si hay un producto para editar, precargar el formulario
  useEffect(() => {
    if (productoToEdit) {
      setNombre(productoToEdit.nombre);
      setDescripcion(productoToEdit.descripcion);
      setPrecio(productoToEdit.precio);
      setStock(productoToEdit.stock);
      // Asegúrate de que id_categoria exista y sea un número para el select
      setIdCategoria(productoToEdit.id_categoria || '');
    } else {
      // Limpiar el formulario si no hay producto para editar
      setNombre('');
      setDescripcion('');
      setPrecio('');
      setStock('');
      setIdCategoria('');
    }
    setError(null);
    setSuccessMessage(null);
  }, [productoToEdit]);

  const handleSubmit = async (e) => {
    e.preventDefault(); // Prevenir el comportamiento por defecto del formulario

    // Validaciones básicas
    if (!nombre || !precio || !stock) {
      setError('Nombre, Precio y Stock son campos obligatorios.');
      return;
    }
    if (isNaN(precio) || parseFloat(precio) < 0) {
      setError('El Precio debe ser un número positivo.');
      return;
    }
    if (isNaN(stock) || parseInt(stock) < 0) {
      setError('El Stock debe ser un número entero positivo.');
      return;
    }

    const productoData = {
      nombre,
      descripcion: descripcion || null, // Enviar null si está vacío para campos opcionales
      precio: parseFloat(precio),
      stock: parseInt(stock),
      // Asegúrate de enviar id_categoria como un número o null si no se selecciona
      id_categoria: idCategoria ? parseInt(idCategoria) : null,
    };

    try {
      let response;
      if (productoToEdit) {
        // Si estamos editando, hacemos un PUT
        response = await axios.put(`http://127.0.0.1:8000/api/productos/${productoToEdit.id}/`, productoData);
        setSuccessMessage('Producto actualizado exitosamente!');
      } else {
        // Si estamos agregando, hacemos un POST
        response = await axios.post('http://127.0.0.1:8000/api/productos/', productoData);
        setSuccessMessage('Producto agregado exitosamente!');
      }
      
      // Limpiar el formulario después de un envío exitoso (solo si es un nuevo producto)
      if (!productoToEdit) {
        setNombre('');
        setDescripcion('');
        setPrecio('');
        setStock('');
        setIdCategoria('');
      }
      setError(null);
      // Notificar al componente padre que se agregó/actualizó un producto
      if (onProductoAdded) {
        onProductoAdded(response.data);
      }
      // Si estamos editando y se cancela la edición, notificar
      if (productoToEdit && onCancelEdit) {
        onCancelEdit();
      }

    } catch (err) {
      console.error("Error al guardar el producto:", err.response ? err.response.data : err.message);
      // Manejar errores de validación de Django u otros errores de la API
      if (err.response && err.response.data) {
        setError(JSON.stringify(err.response.data)); // Mostrar errores específicos de Django
      } else {
        setError('Error al guardar el producto. Inténtalo de nuevo.');
      }
      setSuccessMessage(null);
    }
  };

  return (
    <div className="producto-form-container">
      <h2>{productoToEdit ? 'Editar Producto' : 'Agregar Nuevo Producto'}</h2>
      <form onSubmit={handleSubmit}>
        {error && <p style={{ color: 'red' }}>Error: {error}</p>}
        {successMessage && <p style={{ color: 'green' }}>{successMessage}</p>}

        <div className="form-group">
          <label htmlFor="nombre">Nombre:</label>
          <input
            type="text"
            id="nombre"
            value={nombre}
            onChange={(e) => setNombre(e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="descripcion">Descripción:</label>
          <textarea
            id="descripcion"
            value={descripcion}
            maxLength={2000}
            onChange={(e) => setDescripcion(e.target.value)}
          />
        </div>

        <div className="form-group">
          <label htmlFor="precio">Precio:</label>
          <input
            type="number"
            id="precio"
            value={precio}
            onChange={(e) => setPrecio(e.target.value)}
            step="0.01" // Permite decimales
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="stock">Stock:</label>
          <input
            type="number"
            id="stock"
            value={stock}
            onChange={(e) => setStock(e.target.value)}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="categoria">Categoría:</label>
          <select
            id="categoria"
            value={idCategoria}
            onChange={(e) => setIdCategoria(e.target.value)}
          >
            <option value="">Selecciona una categoría (Opcional)</option>
            {categorias.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {cat.nombre_categoria}
              </option>
            ))}
          </select>
        </div>

        <button type="submit">{productoToEdit ? 'Actualizar Producto' : 'Agregar Producto'}</button>
        {productoToEdit && (
          <button type="button" onClick={onCancelEdit} style={{ marginLeft: '10px', backgroundColor: '#dc3545' }}>
            Cancelar Edición
          </button>
        )}
      </form>
    </div>
  );
}

export default ProductoForm;
