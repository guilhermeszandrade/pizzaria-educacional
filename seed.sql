USE pizzaria_escola;

INSERT INTO roles (name, description) VALUES
('CLIENT', 'Cliente da pizzaria'),
('STAFF', 'Atendimento e cozinha'),
('ADMIN', 'Administrador geral');

-- Senha didática das duas contas internas: Pizza@123
-- Hash PBKDF2-SHA256 compatível com werkzeug.security.check_password_hash.
INSERT INTO users (role_id, name, email, cpf, phone, password_hash, employee_code) VALUES
((SELECT id FROM roles WHERE name='ADMIN'), 'Ana Administradora', 'admin@pizzaria.local', '52998224725', '11999990001', 'pbkdf2:sha256:600000$sala-aula-2026$v9jLhhlNgrUwq5m7YcbUeAJRBt9n6IMQjbpWWVKIi4o=', 'ADM-001'),
((SELECT id FROM roles WHERE name='STAFF'), 'Carlos Atendente', 'funcionario@pizzaria.local', '11144477735', '11999990002', 'pbkdf2:sha256:600000$sala-aula-2026$v9jLhhlNgrUwq5m7YcbUeAJRBt9n6IMQjbpWWVKIi4o=', 'FUNC-001');

INSERT INTO categories (name, slug, sort_order) VALUES
('Tradicionais', 'tradicionais', 1),
('Especiais', 'especiais', 2),
('Pizzas doces', 'doces', 3),
('Bebidas', 'bebidas', 4),
('Sobremesas', 'sobremesas', 5);

INSERT INTO pizza_sizes (name, diameter_cm, slices, sort_order) VALUES
('Pequena', 25, 4, 1), ('Média', 30, 6, 2), ('Grande', 35, 8, 3);

INSERT INTO crusts (name, additional_price) VALUES
('Tradicional', 0.00), ('Catupiry', 8.00), ('Cheddar', 7.00), ('Cream cheese', 9.00);

INSERT INTO products (category_id, name, description, product_type, base_price) VALUES
((SELECT id FROM categories WHERE slug='tradicionais'), 'Mussarela', 'Molho artesanal, mussarela, tomate e orégano.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='tradicionais'), 'Calabresa', 'Calabresa fatiada, cebola e azeitonas.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='tradicionais'), 'Portuguesa', 'Presunto, ovos, cebola, ervilha e mussarela.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='tradicionais'), 'Frango com Catupiry', 'Frango desfiado temperado e requeijão cremoso.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='especiais'), 'Quatro Queijos', 'Mussarela, provolone, parmesão e gorgonzola.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='especiais'), 'Pepperoni', 'Pepperoni especial, mussarela e toque de mel.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='doces'), 'Chocolate', 'Chocolate ao leite e granulado.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='doces'), 'Banana com Canela', 'Banana, açúcar e canela.', 'PIZZA', 0.00),
((SELECT id FROM categories WHERE slug='bebidas'), 'Refrigerante lata 350 ml', 'Consulte as opções disponíveis no balcão.', 'DRINK', 6.00),
((SELECT id FROM categories WHERE slug='bebidas'), 'Refrigerante 2 litros', 'Garrafa de 2 litros.', 'DRINK', 13.00),
((SELECT id FROM categories WHERE slug='bebidas'), 'Água mineral 500 ml', 'Com ou sem gás, conforme disponibilidade.', 'DRINK', 4.00),
((SELECT id FROM categories WHERE slug='sobremesas'), 'Brownie', 'Brownie individual de chocolate.', 'DESSERT', 9.00),
((SELECT id FROM categories WHERE slug='sobremesas'), 'Pudim', 'Fatia individual de pudim caseiro.', 'DESSERT', 8.00);

INSERT INTO pizza_prices (product_id, size_id, price)
SELECT p.id, s.id,
       CASE s.name WHEN 'Pequena' THEN 34.90 WHEN 'Média' THEN 44.90 ELSE 54.90 END
FROM products p CROSS JOIN pizza_sizes s
WHERE p.name IN ('Mussarela', 'Calabresa', 'Portuguesa');

INSERT INTO pizza_prices (product_id, size_id, price)
SELECT p.id, s.id,
       CASE s.name WHEN 'Pequena' THEN 39.90 WHEN 'Média' THEN 49.90 ELSE 62.90 END
FROM products p CROSS JOIN pizza_sizes s
WHERE p.name IN ('Frango com Catupiry', 'Quatro Queijos', 'Pepperoni');

INSERT INTO pizza_prices (product_id, size_id, price)
SELECT p.id, s.id,
       CASE s.name WHEN 'Pequena' THEN 32.90 WHEN 'Média' THEN 42.90 ELSE 52.90 END
FROM products p CROSS JOIN pizza_sizes s
WHERE p.name IN ('Chocolate', 'Banana com Canela');

-- Bairros e valores ilustrativos para a aula; adapte-os à área de entrega real.
INSERT INTO delivery_fees (neighborhood, city, fee) VALUES
('Centro', 'São Paulo', 6.00),
('Bela Vista', 'São Paulo', 7.00),
('Vila Mariana', 'São Paulo', 8.00),
('Saúde', 'São Paulo', 9.00),
('Moema', 'São Paulo', 10.00),
('Pinheiros', 'São Paulo', 10.00),
('Ipiranga', 'São Paulo', 11.00);

INSERT INTO coupons (code, discount_type, discount_value, min_order_total, max_uses, used_count, starts_at, expires_at) VALUES
('BEMVINDO10', 'PERCENT', 10.00, 40.00, 100, 0, '2026-01-01 00:00:00', '2027-12-31 23:59:59'),
('PIZZA5', 'FIXED', 5.00, 35.00, 200, 0, '2026-01-01 00:00:00', '2027-12-31 23:59:59');
