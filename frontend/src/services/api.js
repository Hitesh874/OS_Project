/**
 * AI-OS Doctor - Frontend API Service Client
 * Bridges React UI components to the FastAPI backend ingestion & query endpoints.
 */

import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 8000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getHealthStatus = async () => {
  const response = await apiClient.get('/health');
  return response.data;
};

export const getLatestMetrics = async (deviceId) => {
  const response = await apiClient.get(`/metrics/${deviceId}/latest`);
  return response.data;
};

export const getMetricsHistory = async (deviceId, limit = 60) => {
  const response = await apiClient.get(`/metrics/${deviceId}/history?limit=${limit}`);
  return response.data;
};

export const getDeviceProcesses = async (deviceId) => {
  const response = await apiClient.get(`/metrics/${deviceId}/processes`);
  return response.data;
};

export const getDeviceDiagnostics = async (deviceId) => {
  const response = await apiClient.get(`/ai/${deviceId}/diagnostics`);
  return response.data;
};

export const getHealthScore = async (deviceId) => {
  const response = await apiClient.get(`/ai/${deviceId}/health-score`);
  return response.data;
};

export const getDeviceAnomalies = async (deviceId, limit = 20) => {
  const response = await apiClient.get(`/ai/${deviceId}/anomalies?limit=${limit}`);
  return response.data;
};

export const getDeviceRecommendations = async (deviceId, limit = 10) => {
  const response = await apiClient.get(`/recovery/${deviceId}/recommendations?limit=${limit}`);
  return response.data;
};

export const simulateRecovery = async (deviceId, actionType, recommendationId = null) => {
  const response = await apiClient.post(`/recovery/${deviceId}/simulate`, {
    action_type: actionType,
    recommendation_id: recommendationId,
  });
  return response.data;
};

export const executeSafeRecovery = async (deviceId, actionType, targetPid = null, userConfirmed = true) => {
  const response = await apiClient.post(`/recovery/${deviceId}/execute`, {
    action_type: actionType,
    target_pid: targetPid,
    user_confirmed: userConfirmed,
  });
  return response.data;
};

export const getRecoveryHistory = async (deviceId, limit = 10) => {
  const response = await apiClient.get(`/recovery/${deviceId}/history?limit=${limit}`);
  return response.data;
};

export const triggerStressTest = async (testType, durationSeconds = 10.0) => {
  const response = await apiClient.post('/stress-lab/trigger', {
    test_type: testType,
    duration_seconds: durationSeconds,
  });
  return response.data;
};

export const getStressStatus = async () => {
  const response = await apiClient.get('/stress-lab/status');
  return response.data;
};

export const stopStressTest = async () => {
  const response = await apiClient.post('/stress-lab/stop');
  return response.data;
};

// Authentication & Operator API
export const registerUser = async (email, password, fullName) => {
  const response = await apiClient.post('/auth/register', {
    email,
    password,
    full_name: fullName,
  });
  return response.data;
};

export const loginUser = async (email, password) => {
  const response = await apiClient.post('/auth/login', {
    email,
    password,
  });
  if (response.data?.access_token) {
    localStorage.setItem('aios_token', response.data.access_token);
  }
  return response.data;
};

export const getUserProfile = async () => {
  const token = localStorage.getItem('aios_token');
  const response = await apiClient.get('/auth/me', {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return response.data;
};

// Device Enrollment & Multi-Tenant Inventory
export const enrollDevice = async (deviceData) => {
  const token = localStorage.getItem('aios_token');
  const response = await apiClient.post('/devices/enroll', deviceData, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return response.data;
};

export const listUserDevices = async () => {
  const token = localStorage.getItem('aios_token');
  const response = await apiClient.get('/devices', {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return response.data;
};

export default apiClient;

