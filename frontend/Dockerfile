# Stage 1: Build
FROM node:20-alpine AS builder
WORKDIR /app
ARG VITE_DEMO_LOGIN_USER=
ARG VITE_DEMO_LOGIN_PASSWORD=
ENV VITE_DEMO_LOGIN_USER=$VITE_DEMO_LOGIN_USER
ENV VITE_DEMO_LOGIN_PASSWORD=$VITE_DEMO_LOGIN_PASSWORD
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN VITE_DEMO_LOGIN_USER="$VITE_DEMO_LOGIN_USER" \
    VITE_DEMO_LOGIN_PASSWORD="$VITE_DEMO_LOGIN_PASSWORD" \
    npm run build

# Stage 2: Serve
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
