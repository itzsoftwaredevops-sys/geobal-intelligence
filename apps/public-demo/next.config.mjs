/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  reactStrictMode: true,
  images: { unoptimized: true },
  transpilePackages: [
    "@geobal/design-system",
    "@geobal/localization",
    "@geobal/ui"
  ]
};

export default nextConfig;
