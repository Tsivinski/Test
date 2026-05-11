/**
 * Прокси в dev: браузер ходит на localhost:3000/api/... → бэкенд :8000
 * (тот же origin — без проблем с CORS и смешением localhost / 127.0.0.1).
 */
const { createProxyMiddleware } = require('http-proxy-middleware');

module.exports = function (app) {
  const target = process.env.REACT_APP_PROXY_TARGET || 'http://127.0.0.1:8000';
  app.use(
    '/api',
    createProxyMiddleware({
      target,
      changeOrigin: true,
      ws: true,
    }),
  );
};
