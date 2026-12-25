-- 认证改造：用 argon2 真实哈希替换演示占位密码，并新增第二用户 demo2 用于越权测试。
-- 说明：密码哈希由 `pwdlib[argon2]` 生成（PasswordHash.recommended()）。
--   demo  ->  demo123
--   demo2 ->  demo2123

-- 更新种子用户 demo 的密码为真实 argon2 哈希
UPDATE users
SET password_hash = '$argon2id$v=19$m=65536,t=3,p=4$Xu0a+QWpZJqCwfjM2JvnLQ$G82eJTqy2zsq40QWBpq6JxXJIG3uCfCd6l2XFdJ2Ua4'
WHERE username = 'demo';

-- 新增第二用户 demo2，专用于越权/资源归属隔离测试
INSERT INTO users (id, username, email, password_hash, display_name, status)
VALUES (
    2,
    'demo2',
    'demo2@example.com',
    '$argon2id$v=19$m=65536,t=3,p=4$KiqjBLrhvAA7BOodUm+wrA$L37h6mJVLALhJ5LZcdJT6yglKYyDjBqDoQHXY7FLyEQ',
    '演示用户二',
    'active'
)
ON CONFLICT (id) DO NOTHING;

SELECT setval(pg_get_serial_sequence('users', 'id'), 2, true);
