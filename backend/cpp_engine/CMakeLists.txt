cmake_minimum_required(VERSION 3.9)
set(CMAKE_CXX_STANDARD 17)
project(fog_mode_cpp LANGUAGES CXX)

find_package(aws-lambda-runtime REQUIRED)
add_executable(${PROJECT_NAME} "main.cpp")
target_link_libraries(${PROJECT_NAME} PUBLIC AWS::aws-lambda-runtime)
aws_lambda_package_target(${PROJECT_NAME})