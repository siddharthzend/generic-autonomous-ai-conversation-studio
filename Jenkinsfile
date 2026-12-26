pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    environment {
        IMAGE_NAME = 'agents-talking'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git rev-parse --short HEAD'
            }
        }

        stage('Tests') {
            steps {
                sh '''
                    docker run --rm \
                      -v "$WORKSPACE:/app" \
                      -w /app \
                      python:3.12-slim \
                      bash -lc 'pip install --no-cache-dir -r requirements.txt >/dev/null && python -m pytest -q --junitxml=junit.xml --cov=. --cov-report=term-missing --cov-report=html:coverage-html --cov-report=xml:coverage.xml'
                '''
                publishHTML(target: [
                    allowMissing: false,
                    alwaysLinkToLastBuild: true,
                    keepAll: true,
                    reportDir: 'coverage-html',
                    reportFiles: 'index.html',
                    reportName: 'Test Coverage'
                ])
                junit allowEmptyResults: false,
                    testResults: '**/junit.xml'
            }
        }

        stage('Coverage XML') {
            steps {
                archiveArtifacts artifacts: 'coverage.xml,coverage-html/**/*',
                                 fingerprint: true,
                                 allowEmptyArchive: false
            }
        }

        stage('Feature build') {
            when {
                expression {
                    env.BRANCH_NAME != null &&
                    env.BRANCH_NAME != 'develop' &&
                    env.BRANCH_NAME != 'main' &&
                    env.BRANCH_NAME != 'master'
                }
            }
            steps {
                echo "Feature build: ${env.BRANCH_NAME}"
            }
        }

        stage('Develop build') {
            when {
                expression {
                    env.BRANCH_NAME == 'develop'
                }
            }
            steps {
                echo 'Develop integration build'
            }
        }

        stage('Docker build') {
            steps {
                sh 'docker build -t "$IMAGE_NAME:${BUILD_NUMBER}" -t "$IMAGE_NAME:latest" .'
            }
        }

        stage('Deploy to EC2') {
            when {
                expression {
                    env.BRANCH_NAME == 'master'
                }
            }
            steps {
                withCredentials([
                    sshUserPrivateKey(
                        credentialsId: 'ec2-ssh-key',
                        keyFileVariable: 'SSH_KEY_FILE',
                        usernameVariable: 'EC2_USER'
                    ),
                    string(credentialsId: 'ec2-host', variable: 'EC2_HOST'),
                    string(credentialsId: 'ec2-app-dir', variable: 'EC2_APP_DIR'),
                    string(credentialsId: 'ec2-repository', variable: 'EC2_REPOSITORY'),
                    string(credentialsId: 'google-api-key', variable: 'GOOGLE_API_KEY'),
                    string(credentialsId: 'daily-budget-usd', variable: 'DAILY_BUDGET_USD'),
                    string(credentialsId: 'session-budget-usd', variable: 'SESSION_BUDGET_USD'),
                    string(credentialsId: 'max-discussions-per-user', variable: 'MAX_DISCUSSIONS_PER_USER'),
                    string(credentialsId: 'mysql-database', variable: 'MYSQL_DATABASE'),
                    string(credentialsId: 'mysql-user', variable: 'MYSQL_USER'),
                    string(credentialsId: 'mysql-password', variable: 'MYSQL_PASSWORD'),
                    string(credentialsId: 'mysql-root-password', variable: 'MYSQL_ROOT_PASSWORD'),
                    string(credentialsId: 'admin-records-password', variable: 'ADMIN_RECORDS_PASSWORD')
                ]) {
                    sh '''#!/usr/bin/env bash
                        set -euo pipefail

                        deploy_env="$(mktemp)"
                        trap 'rm -f "$deploy_env"' EXIT
                        cat > "$deploy_env" <<EOF
GOOGLE_API_KEY=$GOOGLE_API_KEY
DAILY_BUDGET_USD=$DAILY_BUDGET_USD
SESSION_BUDGET_USD=$SESSION_BUDGET_USD
MAX_DISCUSSIONS_PER_USER=$MAX_DISCUSSIONS_PER_USER
MYSQL_DATABASE=$MYSQL_DATABASE
MYSQL_USER=$MYSQL_USER
MYSQL_PASSWORD=$MYSQL_PASSWORD
MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD
ADMIN_RECORDS_PASSWORD=$ADMIN_RECORDS_PASSWORD
EOF

                        ssh_opts="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20"
                        scp $ssh_opts -i "$SSH_KEY_FILE" "$deploy_env" \
                          "$EC2_USER@$EC2_HOST:/tmp/agents-talking.env"

                        ssh $ssh_opts -i "$SSH_KEY_FILE" \
                          "$EC2_USER@$EC2_HOST" \
                          APP_DIR="$EC2_APP_DIR" \
                          REPO="$EC2_REPOSITORY" \
                          'bash -s' <<'REMOTE'
set -euo pipefail
APP_DIR=${APP_DIR:-$HOME/agents-talking}
REPO=${REPO:-https://github.com/siddharthzend/generic-autonomous-ai-conversation-studio.git}

if [ -d "$APP_DIR/.git" ]; then
    cd "$APP_DIR"
    git fetch origin main
    git reset --hard origin/main
else
    mkdir -p "$APP_DIR"
    git clone "$REPO" "$APP_DIR"
    cd "$APP_DIR"
fi

install -m 600 /tmp/agents-talking.env .env
rm -f /tmp/agents-talking.env

sudo docker compose build
sudo docker compose up -d --remove-orphans
sudo docker image prune -f
sudo docker compose ps
REMOTE
                    '''
                }
            }
        }
    }

    post {
        failure {
            echo 'Build failed; deployment was not started.'
        }
        success {
            echo 'Tests, Docker build, and deployment completed.'
        }
    }
}
