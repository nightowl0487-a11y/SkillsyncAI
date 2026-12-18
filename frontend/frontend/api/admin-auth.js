import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export async function loginAdmin(email, password){
    const response = await axios.post(`${API_URL}/admin/login`, { email, password })
    return response.data
}

