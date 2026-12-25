import React from 'react';
import ReactDOM from 'react-dom/client';
import { ConfigProvider } from 'antd';
import 'antd/dist/reset.css';
import App from './App';
import './styles.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#0a6c63',
          colorInfo: '#0a6c63',
          colorLink: '#0a6c63',
          colorText: '#1b2b2d',
          colorTextSecondary: '#5d7074',
          colorBgLayout: '#f5f9f8',
          colorBorder: '#dfe9e7',
          borderRadius: 10,
          borderRadiusLG: 16,
          controlHeight: 40,
          fontFamily: 'Inter, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif',
          boxShadowSecondary: '0 18px 50px rgba(8, 60, 56, 0.14)',
        },
        components: {
          Button: {
            borderRadius: 10,
            controlHeight: 40,
            fontWeight: 600,
            primaryShadow: '0 10px 24px rgba(10, 108, 99, 0.24)',
            defaultBorderColor: '#d9e5e3',
          },
          Input: {
            borderRadius: 10,
            controlHeight: 42,
            activeShadow: '0 0 0 3px rgba(18, 165, 148, 0.14)',
          },
          Segmented: {
            borderRadius: 999,
            itemSelectedBg: '#ffffff',
            itemSelectedColor: '#0a6c63',
            trackBg: '#eaf2f0',
          },
          Modal: {
            borderRadiusLG: 22,
          },
          Steps: {
            colorPrimary: '#0a6c63',
          },
        },
      }}
    >
      <App />
    </ConfigProvider>
  </React.StrictMode>,
);
