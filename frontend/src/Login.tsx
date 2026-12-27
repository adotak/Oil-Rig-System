import React, { useState } from 'react';
import { API_URL } from './api';
import './login.css';

interface LoginProps {
  onLogin: (token: string, role: string) => void;
}

export const Login: React.FC<LoginProps> = ({ onLogin }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    try {
      const formData = new URLSearchParams();
      formData.append('username', username);
      formData.append('password', password);

      const res = await fetch(`${API_URL}/api/token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: formData.toString()
      });

      if (!res.ok) {
        throw new Error(res.status === 401 ? 'Wrong username or password.' : 'The server returned an error.');
      }

      const data = await res.json();
      onLogin(data.access_token, data.role);
    } catch (err) {
      setError(err instanceof TypeError ? 'Could not reach the server.' : (err as Error).message);
    }
  };

  return (
    <div className="login-container">
      <div className="login-card">
        <h2>OilRigX C&C Access</h2>
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="username">Username</label>
            <input 
              id="username"
              autoComplete="username"
              type="text" 
              value={username} 
              onChange={e => setUsername(e.target.value)} 
              required 
            />
          </div>
          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input 
              id="password"
              autoComplete="current-password"
              type="password" 
              value={password} 
              onChange={e => setPassword(e.target.value)} 
              required 
            />
          </div>
          {error && <div className="login-error" role="alert">{error}</div>}
          <button type="submit" className="login-btn">ENTER SECURE DASHBOARD</button>
        </form>
        <div className="login-hints">
          <p>Admin: admin / password123</p>
          <p>Viewer: viewer / password123</p>
        </div>
      </div>
    </div>
  );
};
