# ORB-SLAM3, headless, for linux/arm64 and linux/amd64. No ROS.
#   docker build -t phonevio/orbslam3 docker/orbslam3
FROM ubuntu:22.04 AS build
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake git ca-certificates \
      libeigen3-dev libopencv-dev libboost-serialization-dev libssl-dev \
      libgl1-mesa-dev libglew-dev libepoxy-dev libegl1-mesa-dev \
    && rm -rf /var/lib/apt/lists/*
ARG JOBS=4

# Pangolin is a hard link dependency of ORB-SLAM3 even when the viewer is off.
RUN git clone --depth 1 --branch v0.9.2 https://github.com/stevenlovegrove/Pangolin.git /opt/Pangolin \
 && cmake -S /opt/Pangolin -B /opt/Pangolin/build -DCMAKE_BUILD_TYPE=Release \
      -DBUILD_EXAMPLES=OFF -DBUILD_TOOLS=OFF -DBUILD_PANGOLIN_PYTHON=OFF -DBUILD_TESTS=OFF \
 && cmake --build /opt/Pangolin/build -j${JOBS} \
 && cmake --install /opt/Pangolin/build && ldconfig

# Pinned to the upstream master head (unchanged since 2022: v1.0 plus fixes), so every build
# compiles the same code.
ARG ORBSLAM3_COMMIT=4452a3c4ab75b1cde34e5505a36ec3f9edcdc4c4
RUN git clone https://github.com/UZ-SLAMLab/ORB_SLAM3.git /opt/ORB_SLAM3 \
 && cd /opt/ORB_SLAM3 && git checkout ${ORBSLAM3_COMMIT}
WORKDIR /opt/ORB_SLAM3
# Patches: C++14 (required by current Pangolin/Eigen), no -march=native (portable images,
# avoids Eigen alignment mismatches between libraries), viewer off in the EuRoC examples.
RUN sed -i 's/++11/++14/g' CMakeLists.txt Thirdparty/DBoW2/CMakeLists.txt Thirdparty/g2o/CMakeLists.txt Thirdparty/Sophus/CMakeLists.txt \
 && sed -i 's/ -march=native//g' CMakeLists.txt Thirdparty/DBoW2/CMakeLists.txt Thirdparty/g2o/CMakeLists.txt \
 && sed -i 's/System::IMU_MONOCULAR, *true/System::IMU_MONOCULAR, false/' Examples/Monocular-Inertial/mono_inertial_euroc.cc \
 && sed -i 's/System::MONOCULAR, *true/System::MONOCULAR, false/' Examples/Monocular/mono_euroc.cc \
 && sed -i 's/System::IMU_MONOCULAR, *true/System::IMU_MONOCULAR, false/' Examples/Monocular-Inertial/mono_inertial_tum_vi.cc \
 && grep -q 'IMU_MONOCULAR, false' Examples/Monocular-Inertial/mono_inertial_euroc.cc \
 && grep -q 'MONOCULAR, false' Examples/Monocular/mono_euroc.cc \
 && grep -q 'IMU_MONOCULAR, false' Examples/Monocular-Inertial/mono_inertial_tum_vi.cc
RUN for d in DBoW2 g2o Sophus; do \
      cmake -S Thirdparty/$d -B Thirdparty/$d/build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=OFF -DBUILD_EXAMPLES=OFF \
      && cmake --build Thirdparty/$d/build -j${JOBS} || exit 1; done
# The ORB-SLAM3 sources need about 2.5 GB RAM per compiler process; more than 2 jobs gets
# the compiler killed on a default Docker Desktop (8 GB).
ARG SLAM_JOBS=2
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
 && cmake --build build -j${SLAM_JOBS} --target ORB_SLAM3 \
 && cmake --build build -j${SLAM_JOBS} --target mono_inertial_euroc mono_euroc mono_inertial_tum_vi
RUN cd Vocabulary && tar -xf ORBvoc.txt.tar.gz && rm ORBvoc.txt.tar.gz

FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      libopencv-core4.5d libopencv-imgproc4.5d libopencv-imgcodecs4.5d libopencv-features2d4.5d \
      libopencv-calib3d4.5d libopencv-highgui4.5d libopencv-video4.5d \
      libboost-serialization1.74.0 libssl3 libglew2.2 libepoxy0 libegl1 libgl1 libopengl0 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=build /usr/local/lib/ /usr/local/lib/
COPY --from=build /opt/ORB_SLAM3/lib/ /opt/ORB_SLAM3/lib/
COPY --from=build /opt/ORB_SLAM3/Thirdparty/DBoW2/lib/ /opt/ORB_SLAM3/Thirdparty/DBoW2/lib/
COPY --from=build /opt/ORB_SLAM3/Thirdparty/g2o/lib/ /opt/ORB_SLAM3/Thirdparty/g2o/lib/
COPY --from=build /opt/ORB_SLAM3/Vocabulary/ORBvoc.txt /opt/ORB_SLAM3/Vocabulary/ORBvoc.txt
COPY --from=build /opt/ORB_SLAM3/Examples/Monocular-Inertial/mono_inertial_euroc /usr/local/bin/
COPY --from=build /opt/ORB_SLAM3/Examples/Monocular/mono_euroc /usr/local/bin/
COPY --from=build /opt/ORB_SLAM3/Examples/Monocular-Inertial/mono_inertial_tum_vi /usr/local/bin/
RUN ldconfig
WORKDIR /work
