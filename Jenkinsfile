pipeline {
    agent any

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '15'))
        disableConcurrentBuilds()
    }

    parameters {
        choice(name: 'DEPLOY_TARGET', choices: ['helm-local', 'gitops-pr', 'skip'], description: 'Target deployment strategy')
        booleanParam(name: 'RUN_SONARQUBE', defaultValue: false, description: 'Enable SonarQube static analysis & Quality Gate')
        booleanParam(name: 'RUN_AI_ANALYSIS', defaultValue: false, description: 'Enable ForgeAI code review and security analysis')
        string(name: 'DOCKER_REGISTRY', defaultValue: 'docker.io/your-dockerhub-username', description: 'Container registry prefix')
    }

    environment {
        APP_VERSION = "1.0.${BUILD_NUMBER}"
        BACKEND_IMAGE = "${params.DOCKER_REGISTRY}/cloudpulse-backend"
        FRONTEND_IMAGE = "${params.DOCKER_REGISTRY}/cloudpulse-frontend"
        K8S_NAMESPACE = "cloudpulse"
        HELM_RELEASE = "cloudpulse"
    }

    stages {
        stage('Checkout & Metadata') {
            steps {
                checkout scm
                script {
                    env.GIT_SHA = sh(script: "git rev-parse --short HEAD", returnStdout: true).trim()
                }
                echo "Building CloudPulse version=${APP_VERSION}, commit=${env.GIT_SHA}"
            }
        }

        // NEW: AI-POWERED CODE AND SECURITY ANALYSIS
        stage('ForgeAI Code & Security Analysis') {
            when {
                expression { return params.RUN_AI_ANALYSIS == true }
            }
            steps {
                script {
                    def report = forgeAI(
                        analyzers: [
                            'code-review',
                            'vulnerability',
                            'test-gaps',
                            'dependency-risk',
                            'pipeline-advisor',
                            'release-readiness'
                        ],
                        sourceGlob: 'app/**/*.py,app/**/*.js,app/**/*.ts,app/**/*.jsx,app/**/*.tsx',
                        contextInfo: 'CloudPulse DevSecOps project with Python backend, frontend, Docker, Jenkins, Helm and Kubernetes deployment.',
                        failOnCritical: false,
                        failOnSeverity: 'none',
                        minAnalyzerScore: 0
                    )

                    echo "ForgeAI Composite Score: ${report.compositeScore}/10"
                    echo "ForgeAI Findings: ${report.totalFindings}"
                }
            }
        }

        stage('Lint & Unit Tests') {
            steps {
                dir('app/backend') {
                    sh '''
                        python3 -m venv .venv
                        . .venv/bin/activate
                        pip install --upgrade pip
                        pip install -r requirements-dev.txt
                        flake8 app tests --max-line-length=120
                        pytest --junitxml=junit-results.xml --cov=app --cov-report=xml:coverage.xml
                    '''
                }
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'app/backend/junit-results.xml'
                }
            }
        }

        stage('SonarQube SAST & Quality Gate') {
            when {
                expression { return params.RUN_SONARQUBE == true }
            }
            steps {
                withSonarQubeEnv('SonarQube') {
                    sh '''
                        sonar-scanner \
                          -Dsonar.projectKey=cloudpulse-devsecops \
                          -Dsonar.sources=app/backend/app,app/frontend \
                          -Dsonar.tests=app/backend/tests \
                          -Dsonar.python.coverage.reportPaths=app/backend/coverage.xml
                    '''
                }
                timeout(time: 3, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Trivy Filesystem Scan') {
            steps {
                sh '''
                    trivy fs --exit-code 0 --severity HIGH,CRITICAL --format table .
                '''
            }
        }

        stage('Docker Build') {
            steps {
                sh '''
                    docker build \
                      --build-arg APP_VERSION=${APP_VERSION} \
                      --build-arg GIT_SHA=${GIT_SHA} \
                      -t ${BACKEND_IMAGE}:${GIT_SHA} \
                      -t ${BACKEND_IMAGE}:latest \
                      app/backend

                    docker build \
                      -t ${FRONTEND_IMAGE}:${GIT_SHA} \
                      -t ${FRONTEND_IMAGE}:latest \
                      app/frontend
                '''
            }
        }

        stage('Trivy Container Image Scan') {
            steps {
                sh '''
                    trivy image --exit-code 1 --severity CRITICAL --ignore-unfixed ${BACKEND_IMAGE}:${GIT_SHA}
                    trivy image --exit-code 1 --severity CRITICAL --ignore-unfixed ${FRONTEND_IMAGE}:${GIT_SHA}
                '''
            }
        }

        stage('Push Images to Registry') {
            when {
                expression { return params.DEPLOY_TARGET != 'skip' }
            }
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
                    sh '''
                        echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin
                        docker push ${BACKEND_IMAGE}:${GIT_SHA}
                        docker push ${BACKEND_IMAGE}:latest
                        docker push ${FRONTEND_IMAGE}:${GIT_SHA}
                        docker push ${FRONTEND_IMAGE}:latest
                    '''
                }
            }
        }

        stage('Helm Lint & Deploy to Kubernetes') {
            when {
                expression { return params.DEPLOY_TARGET == 'helm-local' }
            }
            steps {
                sh '''
                    helm lint helm/cloudpulse
                    helm upgrade --install ${HELM_RELEASE} helm/cloudpulse \
                      --namespace ${K8S_NAMESPACE} \
                      --create-namespace \
                      --set backend.image.repository=${BACKEND_IMAGE} \
                      --set backend.image.tag=${GIT_SHA} \
                      --set frontend.image.repository=${FRONTEND_IMAGE} \
                      --set frontend.image.tag=${GIT_SHA} \
                      --atomic \
                      --timeout 3m
                '''
            }
        }

        stage('Post-Deploy Smoke Test') {
            when {
                expression { return params.DEPLOY_TARGET == 'helm-local' }
            }
            steps {
                sh '''
                    kubectl rollout status deployment/${HELM_RELEASE}-backend -n ${K8S_NAMESPACE} --timeout=120s
                    kubectl rollout status deployment/${HELM_RELEASE}-frontend -n ${K8S_NAMESPACE} --timeout=120s
                    kubectl get pods -n ${K8S_NAMESPACE} -o wide
                '''
            }
        }
    }

    post {
        success {
            echo "Pipeline succeeded for commit ${env.GIT_SHA} (version ${APP_VERSION})."
        }
        failure {
            echo "Pipeline failed! Note: Helm --atomic automatically rolls back failed releases."
        }
        always {
            sh 'docker image prune -f || true'
        }
    }
}
