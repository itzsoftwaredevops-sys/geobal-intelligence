/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: { unoptimized: true },
  transpilePackages: [
    "@geobal/shared-types",
    "@geobal/design-system",
    "@geobal/localization",
    "@geobal/ui"
  ]
};

export default nextConfig;
