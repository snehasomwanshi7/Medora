# ---- Stage 1: Build (Wolfi Node Image) ----
FROM cgr.dev/chainguard/node:latest-dev AS build

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm install --silent

# Copy source & build
COPY public/ ./public/
COPY src/ ./src/

# Build arg for API URL
ARG REACT_APP_API_URL=/
ENV REACT_APP_API_URL=$REACT_APP_API_URL
ENV CI=false
ENV ESLINT_NO_DEV_ERRORS=true

RUN npm run build


# ---- Stage 2: Serve (Wolfi Nginx Image) ----
FROM cgr.dev/chainguard/nginx:latest

# Copy custom Nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy built static assets
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
