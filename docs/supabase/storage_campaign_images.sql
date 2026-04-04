-- IMG-2 — bucket para imagens de campanha (DALL·E persistidas pela API Nexus)
-- Executar no SQL Editor do Supabase (mesmo projecto que DATABASE_URL).
--
-- A API faz upload com SUPABASE_SERVICE_ROLE_KEY (RLS não aplica ao service role).
-- Bucket público: o front usa `url` estável (/object/public/...).
-- Ajusta file_size_limit / MIME types conforme a tua operação.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'nexus-campaign-images',
  'nexus-campaign-images',
  true,
  10485760,
  array['image/png', 'image/jpeg', 'image/webp']::text[]
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

-- Leitura anónima (URLs públicas no dashboard / publish)
drop policy if exists "nexus_campaign_images_public_read" on storage.objects;
create policy "nexus_campaign_images_public_read"
  on storage.objects
  for select
  to public
  using (bucket_id = 'nexus-campaign-images');

-- Opcional: utilizadores autenticados só leem a própria pasta UUID/...
-- (mais seguro em buckets private + signed URLs; requer mudar public = false
-- e políticas insert/select por auth.uid() — fora do escopo mínimo IMG-2.)
